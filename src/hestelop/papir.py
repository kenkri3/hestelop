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
import sys
import time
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

# V6 er V65-kupongen med V6-valg: 6 rette betaler dobbelt, 5 rette faller bort.
# PAPIR_LOG har fortsatt produkt «V65» (det er resultatnøkkelen hos Rikstoto),
# men avregningen bruker V6-utbetalingen.
V6_FAKTOR = 2.0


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


def write_lookup_tables(starters_csv: Path, outdir: Path) -> None:
    """Aggregerte oppslagstabeller (hest/kusk -> siste kjente features).

    Committes til repoet slik at papir-frysing kan kjøre i CI uten rådata-CSV.
    Dette er egne beregnede aggregater, ikke rådata fra kilden.
    """
    df = pd.read_csv(starters_csv)
    horse = df.groupby("hest_reg").tail(1).copy()
    horse_out = pd.DataFrame(
        {
            "navn_norm": horse["hest_navn"].map(_norm_name),
            "kaldblods": horse["kaldblods"].astype(int),
            "hest_prev_starts": horse["hest_prev_starts"],
            "hest_win_rate": horse["hest_win_rate"],
            "hest_siste5_plass": horse["hest_siste5_plass"],
            "dager_siden_siste": horse["dager_siden_siste"],
        }
    ).drop_duplicates("navn_norm")
    driver = df.groupby("kusk_id").tail(1).copy()
    driver["navn_ren"] = driver["kusk_navn"].map(
        lambda s: re.sub(r"\s*\(.*\)\s*$", "", str(s))
    )
    driver_out = pd.DataFrame(
        {
            "navn_norm": driver["navn_ren"].map(_norm_name),
            "kusk_prev_starts": driver["kusk_prev_starts"],
            "kusk_win_rate": driver["kusk_win_rate"],
        }
    ).drop_duplicates("navn_norm")
    outdir.mkdir(parents=True, exist_ok=True)
    horse_out.to_csv(outdir / "oppslag_hest.csv", index=False)
    driver_out.to_csv(outdir / "oppslag_kusk.csv", index=False)


def _lookup_tables(folder: Path):
    horse, driver = {}, {}
    hp = folder / "oppslag_hest.csv"
    dp = folder / "oppslag_kusk.csv"
    if hp.exists():
        for _, r in pd.read_csv(hp).iterrows():
            horse[str(r["navn_norm"])] = r
    if dp.exists():
        for _, r in pd.read_csv(dp).iterrows():
            driver[str(r["navn_norm"])] = r
    return horse, driver


def _history(starters_csv: Path):
    if starters_csv.exists():
        df = pd.read_csv(starters_csv)
        horse = {}
        for _, r in df.groupby("hest_reg").tail(1).iterrows():
            horse[_norm_name(r["hest_navn"])] = r
        driver = {}
        for _, r in df.groupby("kusk_id").tail(1).iterrows():
            nm = re.sub(r"\s*\(.*\)\s*$", "", str(r["kusk_navn"]))
            driver[_norm_name(nm)] = r
        return df, horse, driver
    horse, driver = _lookup_tables(starters_csv.parent)
    return None, horse, driver


def _lookup(table: dict, navn: str):
    key = _norm_name(navn)
    if key in table:
        return table[key], "treff"
    hits = [v for k, v in table.items() if k.startswith(key) and len(key) >= 6]
    if len(hits) == 1:
        return hits[0], "prefix_treff"
    return None, "fallback"


def _feature_rows(starters: list[dict], horse_tab: dict, driver_tab: dict) -> list[tuple]:
    """Bygg modellrader fra en startliste. Delt av freeze() og selvsjekk()."""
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
    return rows


def _leg_probs(rows: list[tuple], model, feats: list[str]):
    """Prediker og normaliser per avdeling. Returnerer (legs, detaljer)."""
    X = pd.DataFrame([r[2] for r in rows])[feats]
    raw = model.predict_proba(X)[:, 1]
    detailed = []
    by_leg_idx: dict[int, list[int]] = {}
    for idx, (leg, _h, _row, _hm, _dm) in enumerate(rows):
        by_leg_idx.setdefault(leg, []).append(idx)
    ordered_legs = []
    for leg in sorted(by_leg_idx):
        idxs = by_leg_idx[leg]
        tot = sum(raw[list(idxs)]) or 1.0
        # To mål på markedet, lagret side om side så tidsdrift blir målbar:
        # pool_pct er publikums andel nå, odds-implisert er 1/odds (samme form
        # som treningsfeaturen, men med startlistens foreløpige odds).
        pool_sum = sum((rows[i][1].get("pool_pct") or 0) for i in idxs) or 1.0
        odds_raw = {
            i: (1.0 / rows[i][1]["odds"] if rows[i][1].get("odds") else None) for i in idxs
        }
        odds_sum = sum(v for v in odds_raw.values() if v) or 1.0
        lst = []
        for idx in idxs:
            _, h, _row, hm, dm = rows[idx]
            p = float(raw[idx] / tot)
            lst.append((h["startnummer"], p))
            o = odds_raw.get(idx)
            detailed.append(
                {
                    "leg": leg,
                    "startnummer": h["startnummer"],
                    "navn": h["navn"],
                    "kusk": h["kusk"],
                    "pool_pct": h["pool_pct"],
                    "odds": h.get("odds"),
                    "marked_pool": round((h.get("pool_pct") or 0) / pool_sum, 4),
                    "marked_odds": round(o / odds_sum, 4) if o else None,
                    "modell_sannsynlighet": round(p, 4),
                    "hest_oppslag": hm,
                    "kusk_oppslag": dm,
                }
            )
        ordered_legs.append(lst)
    return ordered_legs, detailed


def selvsjekk_lokal(model_path: Path) -> dict:
    """Uten nett: kan modell-picklen lastes og predikere i dette miljøet?

    Dette er sjekken som alltid skal kjøre — den fanger versjonsdrift mellom
    python/sklearn og den lagrede modellen før noen frysing blir feil.
    """
    import sklearn

    with open(model_path, "rb") as f:
        bundle = pickle.load(f)
    model = bundle["modeller"][PRIMAER]["model"]
    feats = bundle["modeller"][PRIMAER]["features"]
    defaults = {
        "spor": 5,
        "startnummer": 5,
        "tillegg_m": 0,
        "auto_start": 1,
        "kaldblods": 0,
        "felt_stoerrelse": 10,
        "hest_prev_starts": 12,
        "hest_win_rate": 0.1,
        "hest_siste5_plass": 4.0,
        "dager_siden_siste": 21,
        "kusk_prev_starts": 200,
        "kusk_win_rate": 0.12,
        "marked_implied": 0.1,
    }
    row = {f: defaults.get(f, 0.0) for f in feats}
    p = float(model.predict_proba(pd.DataFrame([row])[feats])[:, 1][0])
    if not (0.0 <= p <= 1.0):
        raise SystemExit(f"selvsjekk_lokal: ugyldig sannsynlighet {p!r}")
    return {
        "ok": True,
        "python": sys.version.split()[0],
        "pandas": pd.__version__,
        "sklearn": sklearn.__version__,
        "modell": PRIMAER,
        "prove_sannsynlighet": round(p, 6),
    }


def selvsjekk(url: str, starters_csv: Path, model_path: Path, ut: Path) -> dict:
    """Verifiser hele fryse-kjeden uten å skrive i papirloggen.

    Brukes av CI for å bevise at modell-picklen kan lastes og at
    startliste -> features -> system faktisk virker i produksjonsmiljøet.
    """
    lines = fetch_lines(url)
    starters = parse_startlist(lines)
    if not starters:
        raise SystemExit(f"selvsjekk: fant ingen startere på {url}")
    _, horse_tab, driver_tab = _history(starters_csv)
    with open(model_path, "rb") as f:
        bundle = pickle.load(f)
    model = bundle["modeller"][PRIMAER]["model"]
    feats = bundle["modeller"][PRIMAER]["features"]
    rows = _feature_rows(starters, horse_tab, driver_tab)
    ordered_legs, detailed = _leg_probs(rows, model, feats)
    m = re.search(r"/(v\d+)/?$", url, re.I)
    produkt = m.group(1).upper() if m else "V65"
    price = RADPRIS_KR.get(produkt, 1.0)
    selected, n_rows, p_all = build_system(ordered_legs, int(BUDSJETT_KR // price))
    resultat = {
        "ok": True,
        "url": url,
        "python": sys.version.split()[0],
        "pandas": pd.__version__,
        "sklearn": __import__("sklearn").__version__,
        "produkt": produkt,
        "antall_loep": len(ordered_legs),
        "antall_startere": len(detailed),
        "antall_rader": n_rows,
        "p_fulltreff_modell": round(p_all, 6),
        "modell": PRIMAER,
    }
    ut.parent.mkdir(parents=True, exist_ok=True)
    ut.write_text(json.dumps(resultat, indent=2, ensure_ascii=False), encoding="utf-8")
    return resultat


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
    rows = _feature_rows(starters, horse_tab, driver_tab)
    ordered_legs, detailed = _leg_probs(rows, model, feats)
    price = RADPRIS_KR.get(produkt, 1.0)
    budget_rows = int(BUDSJETT_KR // price)
    selected, n_rows, p_all = build_system(ordered_legs, budget_rows)
    armer: dict[str, dict] = {
        "marked": {
            "modell": PRIMAER,
            "system": {str(i + 1): sel for i, sel in enumerate(selected)},
            "antall_rader": n_rows,
            "innsats_simulert_kr": round(n_rows * price, 2),
            "p_fulltreff_modell": round(p_all, 6),
        }
    }
    # Arm 2: ren form-modell uten markedsfeature. Den er den eneste armen som kan
    # svare på om VÅRE features tilfører noe utover markedet — marked-armen er
    # per konstruksjon nesten identisk med favorittene. Se gates.md (Gate 3b).
    form_modell = bundle["modeller"].get("gb_form")
    if form_modell:
        f_legs, f_detailed = _leg_probs(rows, form_modell["model"], form_modell["features"])
        f_sel, f_rows, f_p = build_system(f_legs, budget_rows)
        armer["form"] = {
            "modell": "gb_form",
            "system": {str(i + 1): sel for i, sel in enumerate(f_sel)},
            "antall_rader": f_rows,
            "innsats_simulert_kr": round(f_rows * price, 2),
            "p_fulltreff_modell": round(f_p, 6),
        }
        form_p = {(x["leg"], x["startnummer"]): x["modell_sannsynlighet"] for x in f_detailed}
        for d in detailed:
            d["form_sannsynlighet"] = form_p.get((d["leg"], d["startnummer"]))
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
        "armer": armer,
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
    if div is not None and str(produkt).upper() == "V65":
        # Vi spiller V6 på 6-løpsrundene.
        div = float(div) * V6_FAKTOR
    records = [json.loads(x) for x in PAPIR_LOG.read_text(encoding="utf-8").splitlines() if x.strip()]
    updated = _match_record(records, raceday_key, produkt)
    if updated is not None:
        rec = updated
        def _treff(sel: dict) -> bool:
            return all(
                winners.get(leg) in sel.get(str(i + 1), []) for i, leg in enumerate(legs)
            )

        hit = _treff(rec.get("system") or {})
        rec["status"] = "avregnet"
        rec["vinnere"] = {str(k): v for k, v in winners.items()}
        rec["produkt_vinnere"] = [winners.get(leg) for leg in legs]
        rec["utbetaling_simulert_kr"] = float(div) if (hit and div) else 0.0
        rec["treff"] = bool(hit)
        rec["avregnet"] = datetime.now(ZoneInfo("Europe/Oslo")).isoformat(timespec="minutes")
        # To-armet strøm: avregn hver arm for seg (eldre records har ingen armer).
        for navn, arm in (rec.get("armer") or {}).items():
            arm_hit = _treff(arm.get("system") or {})
            arm["treff"] = bool(arm_hit)
            arm["utbetaling_simulert_kr"] = float(div) if (arm_hit and div) else 0.0
    if updated is None:
        raise SystemExit("Ingen frosset papirrunde funnet for produktet.")
    # Atomisk skriving: temp-fil + rename, så en avbrutt prosess aldri
    # etterlater en halv papirlogg.
    tmp = PAPIR_LOG.with_suffix(".tmp")
    tmp.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8"
    )
    tmp.replace(PAPIR_LOG)
    return updated


# ---------------------------------------------------------------------------
# Automatisering (lokal kjøring + GitHub Actions): avregn forfalte, frys nye.
# ---------------------------------------------------------------------------

SLUG_TIL_KODE = {
    "bjerke": "BJ",
    "jarlsberg": "JA",
    "forus": "FO",
    "momarken": "MO",
    "klosterskogen": "KL",
    "bergen": "BT",
    "biri": "BI",
    "sorlandet": "ST",
    "harstad": "HA",
}


def discover_upcoming(today: str, horizon_days: int = 4) -> list[str]:
    """Finn norske V65/V75-sider publisert på Gratistravtips-forsiden."""
    from datetime import date, timedelta

    html = ""
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                "https://www.gratistravtips.se/",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
            break
        except Exception as e:  # noqa: BLE001 - nettfeil skal ikke krasje auto-kjøringen
            last_err = e
            time.sleep(2 * (attempt + 1))
    if not html:
        raise RuntimeError(f"discover_upcoming: {last_err}")
    links = sorted(
        set(re.findall(r'href="(https://www\.gratistravtips\.se/[a-z-]+/\d{4}-\d{2}-\d{2}/v\d+)"', html))
    )
    start = date.fromisoformat(today)
    end = start + timedelta(days=horizon_days)
    out = []
    for u in links:
        m = re.search(r"/([a-z-]+)/(\d{4}-\d{2}-\d{2})/(v65|v75)$", u)
        if not m or m.group(1) not in SLUG_TIL_KODE:
            continue
        d = date.fromisoformat(m.group(2))
        if start <= d <= end:
            out.append(u)
    return out


def _read_records() -> tuple[list[dict], int]:
    """Les papirloggen tolerant: ugyldige linjer telles, ikke krasj."""
    records, bad = [], 0
    for line in PAPIR_LOG.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            bad += 1
    return records, bad


def auto_paper(starters_csv: Path, model_path: Path) -> dict:
    """Avregn forfalte frosne runder og frys nye publiserte omganger."""
    from datetime import date as _date

    today = _date.today().isoformat()
    summary: dict = {"avregnet": [], "frosset": [], "hoppet_over": []}
    if not PAPIR_LOG.exists():
        PAPIR_LOG.parent.mkdir(parents=True, exist_ok=True)
        PAPIR_LOG.write_text("", encoding="utf-8")
    records, bad_lines = _read_records()
    if bad_lines:
        summary["hoppet_over"].append(f"papirlogg: {bad_lines} ugyldig(e) linje(r) ignorert")
    # 1) Avregn forfalte
    for rec in list(records):
        if rec.get("status") != "frosset":
            continue
        m = re.search(r":(\d{4}-\d{2}-\d{2}):", str(rec.get("runde", "")))
        slug = str(rec.get("runde", "")).split(":")[0]
        if not m or m.group(1) >= today or slug not in SLUG_TIL_KODE:
            continue
        key = f"{SLUG_TIL_KODE[slug]}_NR_{m.group(1)}"
        try:
            settle(key, str(rec.get("produkt", "V65")))
            summary["avregnet"].append(rec["runde"])
        except SystemExit as e:
            summary["hoppet_over"].append(f"{rec['runde']}: {e}")
        except Exception as e:  # noqa: BLE001 - nettfeil logges, stopper ikke resten
            summary["hoppet_over"].append(f"{rec['runde']}: {type(e).__name__}: {e}")
    # 2) Frys nye publiserte omganger
    known = {r.get("runde") for r in records}
    try:
        upcoming = discover_upcoming(today)
    except Exception as e:  # noqa: BLE001
        summary["hoppet_over"].append(f"discover: {type(e).__name__}: {e}")
        upcoming = []
    for url in upcoming:
        m = re.search(r"/([a-z-]+)/(\d{4}-\d{2}-\d{2})/(v\d+)$", url)
        runde = f"{m.group(1)}:{m.group(2)}:{m.group(3).upper()}"
        if runde in known:
            continue
        try:
            freeze(url, starters_csv, model_path)
            summary["frosset"].append(runde)
        except SystemExit as e:
            summary["hoppet_over"].append(f"{url}: {e}")
        except Exception as e:  # noqa: BLE001
            summary["hoppet_over"].append(f"{url}: {type(e).__name__}: {e}")
    return summary
