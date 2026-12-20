"""Flat ut rå racedays til starter-tabell og bygg punkt-i-tid-features.

Lekkasje-regel: alle historikk-features for en start bruker KUN løp med
tidligere starttid (shift per hest/kusk). Markedstreate er tote-odds-implied
fra sluttoddsen (proxy for poolprosent, som ikke finnes i åpne endepunkter);
den brukes som baseline/marked-feature, aldri som historikk-feature.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

FORM_FEATURES = [
    "spor",
    "startnummer",
    "tillegg_m",
    "auto_start",
    "kaldblods",
    "felt_stoerrelse",
    "hest_prev_starts",
    "hest_win_rate",
    "hest_siste5_plass",
    "dager_siden_siste",
    "kusk_prev_starts",
    "kusk_win_rate",
]
MARKET_FEATURE = "marked_implied"

# Rikstotos tote-odds er TOTALAVKASTNING per krone (ikke netto gevinst).
# Bevis (2 283 løp i 2026-datasettet): sum(1/odds) per løp ligger i 1,256-1,295
# (rake ~21 %), mens sum(1/(1+odds)) gir < 1 i 57 % av løpene — en umulig bok.
# Derfor er 1/odds riktig implisitt sannsynlighet; normalisering per løp fjerner
# raken. IKKE bytt til 1/(1+odds) — se docs/marked-konvensjon.md.
IMPLISERT_RAKE = 0.213


def _round_meta(payload: dict) -> dict:
    """{produkt: {race_numbers, utbetaling_full}} fra historic + raceresults."""
    historic = payload.get("historic") or {}
    pools = {}
    for p in historic.get("pools") or []:
        prod = p.get("product")
        if prod in ("V65", "V75") and p.get("raceNumbers"):
            pools[prod] = sorted(p["raceNumbers"])
    progress = (payload.get("raceResults") or {}).get("vGameProgress") or {}
    out = {}
    for prod, legs in pools.items():
        last_leg = str(max(legs))
        step = progress.get(last_leg) or {}
        value = (step.get("value") or {}).get(prod)
        systems = (step.get("numberOfSystems") or {}).get(prod)
        out[prod] = {
            "legs": legs,
            "utbetaling_full_per_rad": float(value) if value is not None else None,
            "systemer_full": float(systems) if systems is not None else None,
        }
    return out


def flatten(raw_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows: list[dict] = []
    round_rows: list[dict] = []
    for path in sorted(raw_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        key = payload.get("raceDayKey") or path.stem
        historic = payload.get("historic") or {}
        track = historic.get("raceDayName") or key
        track_code = historic.get("trackCode") or key.split("_")[0]
        race_info = {r.get("raceNumber"): r for r in payload.get("raceInfo") or []}
        race_times = {
            r.get("raceNumber"): r.get("startTime") for r in historic.get("races") or []
        }
        pools = _round_meta(payload)
        winners = (payload.get("raceResults") or {}).get("raceWinners") or {}
        for prod, meta in pools.items():
            w = {}
            for leg in meta["legs"]:
                ww = (winners.get(str(leg)) or [{}])[0]
                w[leg] = ww.get("startNumber")
            round_rows.append(
                {
                    "runde_id": f"{key}#{prod}",
                    "raceday": key,
                    "produkt": prod,
                    "bane": track,
                    "bane_kode": track_code,
                    "dato": (race_times.get(meta["legs"][0]) or "")[:10],
                    "legs": meta["legs"],
                    "vinnere": w,
                    "utbetaling_full_per_rad": meta["utbetaling_full_per_rad"],
                    "systemer_full": meta["systemer_full"],
                }
            )
        leg_products: dict[int, list[str]] = {}
        for prod, meta in pools.items():
            for leg in meta["legs"]:
                leg_products.setdefault(leg, []).append(prod)
        for race_no_str, race in (payload.get("races") or {}).items():
            race_no = int(race_no_str)
            info = race_info.get(race_no) or {}
            grunn = info.get("distance")
            props = info.get("propositions") or ""
            start_tid = race.get("startTime") or race_times.get(race_no) or ""
            for s in race.get("results") or []:
                if not s.get("horseName"):
                    continue
                place = s.get("place")
                odds_raw = s.get("odds")
                rows.append(
                    {
                        "raceday": key,
                        "bane": track,
                        "bane_kode": track_code,
                        "race_key": f"{key}#{race_no}",
                        "loepnummer": race_no,
                        "start_tid": start_tid,
                        "dato": start_tid[:10],
                        "i_v65": "V65" in leg_products.get(race_no, []),
                        "i_v75": "V75" in leg_products.get(race_no, []),
                        "grunn_distanse": grunn,
                        "dist_hest": s.get("distance"),
                        "tillegg_m": (s.get("distance") or 0) - (grunn or 0)
                        if grunn and s.get("distance")
                        else 0,
                        "auto_start": 1 if info.get("startMethod") == "Auto" else 0,
                        "kaldblods": 1 if "Kaldblods" in props else 0,
                        "startnummer": s.get("startNumber"),
                        "spor": s.get("postPosition") or s.get("startNumber"),
                        "hest_navn": s.get("horseName"),
                        "hest_reg": s.get("horseRegistrationNumber") or s.get("horseName"),
                        "kusk_id": str(s.get("driverId") or s.get("driverName") or ""),
                        "kusk_navn": s.get("driverName"),
                        "plassering": place if place is not None else 0,
                        "vant": 1 if place == 1 else 0,
                        "odds_tote": float(odds_raw) / 10.0 if odds_raw else None,
                        "km_tid": s.get("kmTime"),
                    }
                )
    starts = pd.DataFrame(rows)
    rounds = pd.DataFrame(round_rows)
    return starts, rounds


def _shrunk_rate(wins_before: pd.Series, starts_before: pd.Series, prior_a=1.0, prior_b=10.0):
    return (wins_before + prior_a) / (starts_before + prior_a + prior_b)


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["start_tid"] = pd.to_datetime(df["start_tid"], errors="coerce")
    df = df.sort_values(["start_tid", "race_key", "startnummer"]).reset_index(drop=True)
    df["plass_eff"] = df["plassering"].where(df["plassering"] >= 1, 8)

    # Hest-historikk (kun tidligere starter)
    g = df.groupby("hest_reg", sort=False)
    starts_before = g.cumcount()
    wins_before = g["vant"].cumsum() - df["vant"]
    df["hest_prev_starts"] = starts_before
    df["hest_win_rate"] = _shrunk_rate(wins_before, starts_before)
    last5 = (
        g["plass_eff"].transform(lambda x: x.shift(1).rolling(5, min_periods=1).mean())
    )
    df["hest_siste5_plass"] = last5.fillna(8.0)
    prev_time = g["start_tid"].shift(1)
    df["dager_siden_siste"] = (
        (df["start_tid"] - prev_time).dt.total_seconds() / 86400.0
    ).fillna(365.0).clip(upper=730)

    # Kusk-historikk
    gk = df.groupby("kusk_id", sort=False)
    k_starts = gk.cumcount()
    k_wins = gk["vant"].cumsum() - df["vant"]
    df["kusk_prev_starts"] = k_starts
    df["kusk_win_rate"] = _shrunk_rate(k_wins, k_starts, prior_a=2.0, prior_b=20.0)

    df["felt_stoerrelse"] = df.groupby("race_key")["startnummer"].transform("count")

    # Marked: tote-odds-implied, normalisert per løp (sluttodds-proxy)
    raw = 1.0 / df["odds_tote"].where(df["odds_tote"] > 0)
    fill = raw.groupby(df["race_key"]).transform("median")
    raw = raw.fillna(fill).fillna(0.05)
    df["marked_implied"] = raw / raw.groupby(df["race_key"]).transform("sum")
    return df


def utbetaling_statistikk(rounds: pd.DataFrame) -> dict:
    """Historisk fulltreff-utbetaling per rad (kun omganger med vinner).

    V6 er V65 med V6-valg: 6 rette betaler det dobbelte, og 5 rette faller bort.
    V6-raden er derfor 2 x V65s 6-rett-utbetaling for de samme omgangene.
    """
    out: dict = {}
    for prod, g in rounds.groupby("produkt"):
        s = g["utbetaling_full_per_rad"].dropna()
        s = s[s > 0]
        if len(s) == 0:
            continue
        out[str(prod)] = {
            "n": int(len(s)),
            "median_kr": float(s.median()),
            "p25_kr": float(s.quantile(0.25)),
            "p75_kr": float(s.quantile(0.75)),
        }
    v65 = out.get("V65")
    if v65:
        out["V6"] = {
            "n": v65["n"],
            "median_kr": v65["median_kr"] * 2,
            "p25_kr": v65["p25_kr"] * 2,
            "p75_kr": v65["p75_kr"] * 2,
        }
    return out


def build_dataset(raw_dir: Path, out_csv: Path, rounds_csv: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    starts, rounds = flatten(raw_dir)
    if starts.empty:
        raise SystemExit("Ingen startere i rådata — kjør 'hent' først.")
    starts = add_features(starts)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    starts.to_csv(out_csv, index=False)
    rounds.to_csv(rounds_csv, index=False)
    return starts, rounds
