"""Papirhandel: frys prognoser før start, avregn etter løp. Kun simulering.

Før-start-kilde for kommende runder: Gratistravtips utvidede startliste
(siste-5-form, kusk, odds og poolprosent per hest). V1-features som ikke finnes
på siden (hest-/kusk-formrate) slås opp i vår egen historikk på navn og merkes
som treff/fallback i frys-loggen — aldri stille om.
"""
from __future__ import annotations

import json
import pickle
import re
import urllib.request
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import rikstoto
from .backtest import build_system, RADPRIS_KR, BUDSJETT_KR
from .modeller import PRIMAER

ROOT = Path(__file__).resolve().parents[2]
PAPIR_LOG = ROOT / "reports" / "papirhandel.jsonl"


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if tag in ("tr", "p", "div", "li", "h1", "h2", "h3", "br"):
            self.out.append("\n")
        if tag in ("td", "th"):
            self.out.append(" | ")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, d):
        if not self.skip and d.strip():
            self.out.append(d.strip() + " ")


def fetch_lines(url: str) -> list[str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
            "Accept-Language": "sv-SE,sv;q=0.9",
        },
    )
    html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "ignore")
    p = _Text()
    p.feed(html)
    return [ln.strip() for ln in "".join(p.out).splitlines() if ln.strip() and ln.strip() != "|"]


STARTER_RE = re.compile(r"^\|\s*(\d+)\s+(.+?)\s+[hsv]\d+\b")
LEG_RE = re.compile(r"^V(\d+)-(\d+)\b")
DIST_RE = re.compile(r"(\d+)\s*meter\s+(autostart|voltstart)", re.I)


def parse_startlist(lines: list[str]) -> list[dict]:
    """Parse utvidet startliste (andre forekomst av ben-headerne)."""
    starters: list[dict] = []
    leg = None
    auto = 0
    seen_headers = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        m_leg = LEG_RE.match(line)
        if m_leg and ("meter" in (lines[i + 1] if i + 1 < len(lines) else "")):
            seen_headers += 1
            if seen_headers >= 2:  # andre forekomst = utvidet liste
                leg = int(m_leg.group(2))
                dm = DIST_RE.search(lines[i + 1])
                auto = 1 if dm and dm.group(2).lower() == "autostart" else 0
            i += 1
            continue
        m = STARTER_RE.match(line) if leg else None
        if m and i + 2 < len(lines) and "Senaste 5" in lines[i + 1] + lines[i + 2]:
            nr = int(m.group(1))
            navn = m.group(2).replace("..", "").strip().rstrip("*").strip()
            kusk = lines[i + 1].split("|")[0].strip().lstrip("| ").strip()
            joined = lines[i + 1] + " " + lines[i + 2]
            pm = re.search(r"\|\s*([\d.,]+)\s*\|\s*([\d.,]+)%\s*\|\s*(\d+)\s*m", joined)
            odds = float(pm.group(1).replace(",", ".")) if pm else None
            pct = float(pm.group(2).replace(",", ".")) if pm else 0.0
            dist = int(pm.group(3)) if pm else None
            s5 = re.search(r"Senaste 5:.*?\s(\d{1,2})\s+[\d.,]+\s*(?:a|g|k|m)?\s", joined)
            starters.append(
                {
                    "leg": leg,
                    "startnummer": nr,
                    "navn": navn,
                    "navn_ra": m.group(2).strip(),
                    "kusk": kusk,
                    "odds": odds,
                    "pool_pct": pct,
                    "dist_m": dist,
                    "auto_start": auto,
                    "siste5_forste_plass": int(s5.group(1)) if s5 else None,
                }
            )
            i += 3
            continue
        i += 1
    if not starters:
        raise SystemExit("Fant ingen startere i startlisten (siden kan være strippet).")
    return starters


def _norm_name(s: str) -> str:
    return re.sub(r"[^a-zåøæ0-9 ]", "", (s or "").lower()).strip()


def _history(starters_csv: Path):
    df = pd.read_csv(starters_csv)
    horse = {}
    for _, r in df.groupby("hest_reg").tail(1).iterrows():
        horse[_norm_name(r["hest_navn"])] = r
    driver = {}
    for _, r in df.groupby("kusk_id").tail(1).iterrows():
        nm = re.sub(r"\s*\(.*\)\s*$", "", str(r["kusk_navn"]))
        driver[_norm_name(nm)] = r
    return df, horse, driver


def _lookup(table: dict, navn: str):
    key = _norm_name(navn)
    if key in table:
        return table[key], "treff"
    hits = [v for k, v in table.items() if k.startswith(key) and len(key) >= 6]
    if len(hits) == 1:
        return hits[0], "prefix_treff"
    return None, "fallback"


def freeze(url: str, starters_csv: Path, model_path: Path) -> dict:
    lines = fetch_lines(url)
    starters = parse_startlist(lines)
    _, horse_tab, driver_tab = _history(starters_csv)
    with open(model_path, "rb") as f:
        bundle = pickle.load(f)
    model = bundle["modeller"][PRIMAER]["model"]
    feats = bundle["modeller"][PRIMAER]["features"]
    m = re.search(r"/(\d{4}-\d{2}-\d{2})/(v\d+)", url, re.I)
    runde = f"{url.rstrip('/').split('/')[-3]}:{m.group(1)}:{m.group(2).upper()}" if m else url
    produkt = m.group(2).upper() if m else "V65"
    legs: dict[int, list[dict]] = {}
    for s in starters:
        legs.setdefault(s["leg"], []).append(s)
    rows = []
    for leg, hs in legs.items():
        min_dist = min(h["dist_m"] or 0 for h in hs)
        pool_sum = sum(h["pool_pct"] for h in hs) or 100.0
        for h in hs:
            hr, h_match = _lookup(horse_tab, h["navn"])
            dr, d_match = _lookup(driver_tab, h["kusk"])
            row = {
                "spor": h["startnummer"],
                "startnummer": h["startnummer"],
                "tillegg_m": (h["dist_m"] or min_dist) - min_dist,
                "auto_start": h["auto_start"],
                "kaldblods": int(hr["kaldblods"]) if hr is not None else 0,
                "felt_stoerrelse": len(hs),
                "hest_prev_starts": float(hr["hest_prev_starts"]) if hr is not None else 10.0,
                "hest_win_rate": float(hr["hest_win_rate"]) if hr is not None else 0.09,
                "hest_siste5_plass": float(hr["hest_siste5_plass"])
                if hr is not None
                else float(h["siste5_forste_plass"] or 8),
                "dager_siden_siste": float(hr["dager_siden_siste"]) if hr is not None else 60.0,
                "kusk_prev_starts": float(dr["kusk_prev_starts"]) if dr is not None else 20.0,
                "kusk_win_rate": float(dr["kusk_win_rate"]) if dr is not None else 0.09,
                "marked_implied": (h["pool_pct"] / pool_sum) if pool_sum else 0.0,
            }
            rows.append((leg, h, row, h_match, d_match))
    X = pd.DataFrame([r[2] for r in rows])[feats]
    raw = model.predict_proba(X)[:, 1]
    # normaliser per avdeling
    leg_probs: dict[int, list[tuple[int, float]]] = {}
    detailed = []
    for (leg, h, row, hm, dm), p in zip(rows, raw):
        pass
    by_leg_idx: dict[int, list[int]] = {}
    for idx, (leg, h, row, hm, dm) in enumerate(rows):
        by_leg_idx.setdefault(leg, []).append(idx)
    for leg, idxs in by_leg_idx.items():
        tot = sum(raw[list(idxs)]) or 1.0
        lst = []
        for idx in idxs:
            _, h, row, hm, dm = rows[idx]
            p = float(raw[idx] / tot)
            lst.append((h["startnummer"], p))
            detailed.append(
                {
                    "leg": leg,
                    "startnummer": h["startnummer"],
                    "navn": h["navn"],
                    "kusk": h["kusk"],
                    "pool_pct": h["pool_pct"],
                    "modell_sannsynlighet": round(p, 4),
                    "hest_oppslag": hm,
                    "kusk_oppslag": dm,
                }
            )
        leg_probs[leg] = lst
    ordered_legs = [leg_probs[k] for k in sorted(leg_probs)]
    price = RADPRIS_KR.get(produkt, 1.0)
    budget_rows = int(BUDSJETT_KR // price)
    selected, n_rows, p_all = build_system(ordered_legs, budget_rows)
    now = datetime.now(ZoneInfo("Europe/Oslo")).isoformat(timespec="minutes")
    record = {
        "runde": runde,
        "produkt": produkt,
        "kilde_url": url,
        "frosset": now,
        "status": "frosset",
        "innsats_simulert_kr": round(n_rows * price, 2),
        "antall_rader": n_rows,
        "system": {str(i + 1): sel for i, sel in enumerate(selected)},
        "p_fulltreff_modell": round(p_all, 6),
        "startere": detailed,
    }
    PAPIR_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(PAPIR_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def _match_record(records: list[dict], raceday_key: str, produkt: str) -> dict | None:
    """Finn frosset record for nøyaktig denne racedagen (dato i runde-id)."""
    date_part = raceday_key.rsplit("_", 1)[-1]
    for rec in records:
        if rec.get("status") != "frosset" or rec.get("produkt") != produkt:
            continue
        if date_part in str(rec.get("runde", "")):
            return rec
    return None


def settle(raceday_key: str, produkt: str) -> dict:
    data = rikstoto.get_json(f"results/racedays/{raceday_key}/raceresults")["result"]
    winners = {
        int(k): (v[0]["startNumber"] if v else None)
        for k, v in (data.get("raceWinners") or {}).items()
    }
    if not winners or all(v is None for v in winners.values()):
        raise SystemExit(
            f"Ingen vinnere registrert for {raceday_key} ennå — løpet er ikke avregnet hos Rikstoto."
        )
    progress = data.get("vGameProgress") or {}
    legs_sorted = sorted(winners.keys())
    # finn riktige ben for produktet fra vGameWinnerRanks om mulig
    ranks = data.get("vGameWinnerRanks") or {}
    legs = [
        n for n in legs_sorted
        if produkt in ((ranks.get(str(n)) or [{}])[0].get("rank") or {})
    ] or legs_sorted
    last = str(max(legs)) if legs else None
    div = ((progress.get(last) or {}).get("value") or {}).get(produkt) if last else None
    records = [json.loads(x) for x in PAPIR_LOG.read_text(encoding="utf-8").splitlines() if x.strip()]
    updated = _match_record(records, raceday_key, produkt)
    if updated is not None:
        rec = updated
        sel = rec.get("system") or {}
        hit = all(
            winners.get(leg) in sel.get(str(i + 1), []) for i, leg in enumerate(legs)
        )
        rec["status"] = "avregnet"
        rec["vinnere"] = {str(k): v for k, v in winners.items()}
        rec["utbetaling_simulert_kr"] = float(div) if (hit and div) else 0.0
        rec["treff"] = bool(hit)
        rec["avregnet"] = datetime.now(ZoneInfo("Europe/Oslo")).isoformat(timespec="minutes")
    if updated is None:
        raise SystemExit("Ingen frosset papirrunde funnet for produktet.")
    PAPIR_LOG.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8"
    )
    return updated
