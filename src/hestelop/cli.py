"""CLI: python -m hestelop {hent|bygg|tren|backtest|lag-side|papir-frys|papir-avslutt}"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "rikstoto"
PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
MODELS = ROOT / "models"


def _p(s: str) -> date:
    return date.fromisoformat(s)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="hestelop")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("hent")
    p.add_argument("--fra", default="2026-01-01")
    p.add_argument("--til", default="2026-12-10")
    p.add_argument("--limit", type=int, default=None)
    sub.add_parser("bygg")
    sub.add_parser("tren")
    sub.add_parser("backtest")
    sub.add_parser("lag-side")
    pf = sub.add_parser("papir-frys")
    pf.add_argument("url")
    pf.add_argument("--tving", action="store_true", help="Frys på nytt selv om runden finnes")
    pf.add_argument("--torrkjoer", action="store_true",
                    help="Kjør hele fryse-kjeden, men skriv til temp i stedet for papirloggen")
    pa = sub.add_parser("papir-avslutt")
    pa.add_argument("raceday")
    pa.add_argument("produkt")
    sub.add_parser("papir-auto")
    sub.add_parser("forny")
    ss = sub.add_parser("selvsjekk")
    ss.add_argument("--url", default=None, help="Startliste-URL (standard: siste frosne runde)")
    ss.add_argument("--ut", default=None, help="Hvor resultatet skrives (standard: temp)")
    ss.add_argument("--lokal", action="store_true", help="Kun modell-picklen, uten nett")
    args = ap.parse_args(argv)

    if args.cmd == "hent":
        from . import rikstoto
        summary = rikstoto.collect(_p(args.fra), _p(args.til), RAW, args.limit)
        (REPORTS).mkdir(parents=True, exist_ok=True)
        (REPORTS / "hent.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps(summary, indent=2))
    elif args.cmd == "bygg":
        from .features import build_dataset
        from .papir import write_lookup_tables
        starts, rounds = build_dataset(RAW, PROC / "starter.csv", PROC / "omganger.csv")
        write_lookup_tables(PROC / "starter.csv", PROC)
        print(f"startere={len(starts)} omganger={len(rounds)} "
              f"datoer={starts['dato'].min()}..{starts['dato'].max()}")
    elif args.cmd == "tren":
        import pandas as pd
        from .modeller import train_evaluate, save_models
        df = pd.read_csv(PROC / "starter.csv")
        metrics, fitted, _ = train_evaluate(df)
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / "metrics.json").write_text(
            json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
        save_models(fitted, MODELS / "modell.pkl", metrics["cutoff_dato"])
        print(json.dumps(metrics["gate3"], indent=2, ensure_ascii=False))
        for n, m in metrics["modeller"].items():
            print(f"{n}: logloss={m['log_loss']:.4f} topp1={m['topp1_andel']:.3f}")
    elif args.cmd == "backtest":
        import pandas as pd
        from .modeller import train_evaluate, save_models, PRIMAER
        from .backtest import simulate
        df = pd.read_csv(PROC / "starter.csv")
        metrics, fitted, test = train_evaluate(df)
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / "metrics.json").write_text(
            json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
        save_models(fitted, MODELS / "modell.pkl", metrics["cutoff_dato"])
        rounds = pd.read_csv(PROC / "omganger.csv")
        import ast
        rounds["legs"] = rounds["legs"].apply(ast.literal_eval)
        sim = simulate(test, rounds, f"p_{PRIMAER}", "p_marked")
        for key in sim:
            sim[key].pop("kurve", None)
        out = {**sim, "gate3": metrics["gate3"], "cutoff_dato": metrics["cutoff_dato"],
               "primaermodell": PRIMAER}
        (REPORTS / "backtest.json").write_text(
            json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(out, indent=2, ensure_ascii=False))
    elif args.cmd == "lag-side":
        from .lag_side import write_side
        print("skrev", write_side())
    elif args.cmd == "papir-frys":
        import re
        from .papir import freeze, PAPIR_LOG
        m = re.search(r"/(\d{4}-\d{2}-\d{2})/(v\d+)", args.url, re.I)
        if m and PAPIR_LOG.exists() and not args.tving and not args.torrkjoer:
            slug = args.url.rstrip("/").split("/")[-3]
            runde = f"{slug}:{m.group(1)}:{m.group(2).upper()}"
            for line in PAPIR_LOG.read_text(encoding="utf-8").splitlines():
                if line.strip() and json.loads(line).get("runde") == runde:
                    raise SystemExit(f"{runde} er allerede frosset. Bruk --tving for å fryse på nytt.")
        import tempfile
        if args.torrkjoer:
            from . import papir as papir_mod
            papir_mod.PAPIR_LOG = Path(tempfile.mkdtemp()) / "torrkjoer.jsonl"
            print("TØRRKJØRING: papirloggen røres ikke.")
        rec = freeze(args.url, PROC / "starter.csv", MODELS / "modell.pkl")
        print(json.dumps({k: rec[k] for k in
                          ("runde", "produkt", "frosset", "innsats_simulert_kr",
                           "antall_rader", "p_fulltreff_modell")}, indent=2, ensure_ascii=False))
        print("system:", rec["system"])
    elif args.cmd == "papir-avslutt":
        from .papir import settle
        rec = settle(args.raceday, args.produkt.upper())
        print(json.dumps({k: rec.get(k) for k in
                          ("runde", "status", "treff", "utbetaling_simulert_kr")},
                         indent=2, ensure_ascii=False))
    elif args.cmd == "papir-auto":
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from .papir import auto_paper
        from .lag_side import write_side
        summary = auto_paper(PROC / "starter.csv", MODELS / "modell.pkl")
        # Driftlogg: gjør stille feil i oppdagelse/frysing synlige over tid.
        REPORTS.mkdir(parents=True, exist_ok=True)
        entry = {
            "tid": datetime.now(ZoneInfo("Europe/Oslo")).isoformat(timespec="minutes"),
            **summary,
        }
        with open(REPORTS / "auto_log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        write_side()
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    elif args.cmd == "selvsjekk":
        import tempfile
        from .papir import selvsjekk, selvsjekk_lokal, PAPIR_LOG
        if args.lokal:
            print(json.dumps(selvsjekk_lokal(MODELS / "modell.pkl"), indent=2, ensure_ascii=False))
            return
        url = args.url
        if not url and PAPIR_LOG.exists():
            for line in reversed(PAPIR_LOG.read_text(encoding="utf-8").splitlines()):
                if line.strip():
                    url = json.loads(line).get("kilde_url")
                    if url:
                        break
        if not url:
            raise SystemExit("selvsjekk: ingen --url og ingen frosset runde med kilde_url.")
        ut = Path(args.ut) if args.ut else Path(tempfile.mkdtemp()) / "selvsjekk.json"
        resultat = selvsjekk(url, PROC / "starter.csv", MODELS / "modell.pkl", ut)
        print(json.dumps(resultat, indent=2, ensure_ascii=False))
    elif args.cmd == "forny":
        # Hent ferdigkjorte løp siden siste datasett-dato og regenerer
        # oppslagstabeller. Modellen røres IKKE (papirmodellen er frosset).
        import pandas as pd
        from datetime import datetime, timedelta
        from zoneinfo import ZoneInfo
        from .rikstoto import collect
        from .features import build_dataset
        from .papir import write_lookup_tables
        today = datetime.now(ZoneInfo("Europe/Oslo")).date()
        til = today - timedelta(days=1)
        starter = PROC / "starter.csv"
        if starter.exists():
            last = pd.read_csv(starter, usecols=["dato"])["dato"].max()
            fra = date.fromisoformat(str(last)) + timedelta(days=1)
        else:
            fra = date(2026, 1, 1)
        summary = {"fra": str(fra), "til": str(til), "nye_racedays": 0}
        if fra <= til:
            summary.update(collect(fra, til, RAW))
        starts, rounds = build_dataset(RAW, starter, PROC / "omganger.csv")
        write_lookup_tables(starter, PROC)
        from .features import utbetaling_statistikk
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / "utbetaling.json").write_text(
            json.dumps(utbetaling_statistikk(rounds), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        summary["startere_totalt"] = int(len(starts))
        summary["siste_dato"] = str(starts["dato"].max())
        print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
