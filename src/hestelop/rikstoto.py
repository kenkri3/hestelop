"""Klient og innsamling mot Norsk Rikstotos åpne resultater-API (ingen innlogging).

Ende punkter (avdekket fra rikstoto.no-klientkode, chunk-HSXQTJ6K / chunk-JTGFIEVL):
  GET /api/results/racedays/{fra}/{til}/list      -> racedays med pools per dag
  GET /api/results/racedays/{key}/raceresults     -> vinnere + vGameProgress (verdi per steg)
  GET /api/results/raceDays/{key}/{n}/completeresults -> alle startere i løpet
  GET /api/racedays/{key}/raceInfo                -> distanse, startmetode, proposisjoner
  GET /api/racedays/historic/{key}                -> pools/metadata for historisk dag
  GET /api/bettinginfo/priceinfo                  -> radpriser (øre)

Bruk er privat forskningsinnsamling med lav hastighet. Rådata lagres lokalt
(data/raw/, gitignored) og republiseres ikke.
"""
from __future__ import annotations

import json
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

BASE = "https://www.rikstoto.no/api"
UA = {"User-Agent": "Mozilla/5.0 (hestelop research; python-urllib)"}


def get_json(path: str, retries: int = 3, delay: float = 0.15) -> dict:
    url = f"{BASE}/{path.lstrip('/')}"
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                time.sleep(delay)
                return json.load(r)
        except Exception as e:  # noqa: BLE001 - retry med backoff
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GET {url} feilet: {last}")


def daterange_chunks(start: date, end: date, days: int = 7):
    cur = start
    while cur <= end:
        hi = min(cur + timedelta(days=days - 1), end)
        yield cur, hi
        cur = hi + timedelta(days=1)


def list_racedays(start: date, end: date) -> list[dict]:
    """Alle racedays i perioden (alle land/sporter), fra resultatlisten."""
    out: list[dict] = []
    for lo, hi in daterange_chunks(start, end, 7):
        data = get_json(f"results/racedays/{lo.isoformat()}/{hi.isoformat()}/list")
        for day in data.get("result") or []:
            for rd in day.get("raceDays") or []:
                rd["_list_date"] = day.get("date")
                out.append(rd)
    return out


def is_norwegian_trav_v(rd: dict) -> bool:
    pools = {p.get("product") for p in rd.get("pools") or []}
    return (
        rd.get("countryIsoCode") == "NO"
        and rd.get("sportType") == "T"
        and bool(pools & {"V65", "V75"})
    )


def fetch_raceday(key: str, outdir: Path) -> dict:
    """Hent og cache én raceday komplett (alle løp). Returnerer rådict."""
    cache = outdir / f"{key}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    historic = get_json(f"racedays/historic/{key}").get("result") or {}
    race_info = get_json(f"racedays/{key}/raceInfo").get("result") or []
    race_results = get_json(f"results/racedays/{key}/raceresults").get("result") or {}
    races = {}
    race_numbers = sorted(
        {r.get("raceNumber") for r in historic.get("races") or [] if r.get("raceNumber")}
    )
    for n in race_numbers:
        try:
            races[str(n)] = (
                get_json(f"results/raceDays/{key}/{n}/completeresults").get("result") or {}
            )
        except RuntimeError:
            races[str(n)] = {}
    payload = {
        "raceDayKey": key,
        "historic": historic,
        "raceInfo": race_info,
        "raceResults": race_results,
        "races": races,
    }
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return payload


def collect(start: date, end: date, outdir: Path, limit: int | None = None,
            workers: int = 5) -> dict:
    from concurrent.futures import ThreadPoolExecutor, as_completed

    days = [r for r in list_racedays(start, end) if is_norwegian_trav_v(r)]
    days.sort(key=lambda r: r.get("startTime") or "")
    if limit:
        days = days[:limit]
    print(f"Fant {len(days)} norske trav-dager med V65/V75 i perioden.", flush=True)
    ok, fail = 0, 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fetch_raceday, rd["raceDay"], outdir): rd["raceDay"] for rd in days}
        for i, fut in enumerate(as_completed(futs), 1):
            key = futs[fut]
            try:
                fut.result()
                ok += 1
            except Exception as e:  # noqa: BLE001
                fail += 1
                print(f"[{i}/{len(days)}] FEIL {key}: {e}", flush=True)
            if i % 25 == 0:
                print(f"[{i}/{len(days)}] hentet ok={ok} feil={fail}", flush=True)
    summary = {"racedays": len(days), "ok": ok, "fail": fail,
               "fra": str(start), "til": str(end)}
    print("FERDIG", summary, flush=True)
    return summary
