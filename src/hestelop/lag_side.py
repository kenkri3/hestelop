"""Generer docs/index.html (GitHub Pages) fra reports/*.json. Statisk, ingen server."""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, default=None):
    p = ROOT / "reports" / name
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return default


def _fmt(x, digits=4):
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "JA" if x else "NEI"
    if isinstance(x, float):
        return f"{x:.{digits}f}"
    return html.escape(str(x))


def render() -> str:
    metrics = _load("metrics.json")
    back = _load("backtest.json")
    now = datetime.now(ZoneInfo("Europe/Oslo")).strftime("%d.%m.%Y kl. %H:%M")
    modell_rows = ""
    gate_html = "<p>Modell-evaluering (fase 3) er ikke kjørt ennå.</p>"
    if metrics:
        for name, m in metrics.get("modeller", {}).items():
            modell_rows += (
                "<tr><td>" + html.escape(name) + "</td>"
                f"<td>{_fmt(m.get('log_loss'))}</td>"
                f"<td>{_fmt(m.get('brier'))}</td>"
                f"<td>{_fmt(m.get('topp1_andel'), 3)}</td></tr>\n"
            )
        g = metrics.get("gate3", {})
        verdict = "Passert" if g.get("passert") else "Ikke passert"
        gate_html = (
            f"<p><strong>Gate 3:</strong> {html.escape(str(g.get('kriterium', '')))} — "
            f"<strong>{verdict}</strong> (margin {_fmt(g.get('margin_log_loss'))} i log-loss). "
            f"Holdout: {html.escape(str(metrics.get('test_fra_til')))}, "
            f"{metrics.get('test_rader', '—')} startere i {metrics.get('modeller', {}).get('marked', {}).get('n_loep', '—')} løp.</p>"
        )
    back_html = "<p>Backtest (fase 4) er ikke kjørt ennå.</p>"
    if back:
        rows = ""
        for key in ("modell", "kontroll_marked"):
            b = back.get(key, {})
            roi = b.get("roi")
            rows += (
                f"<tr><td>{html.escape(key)}</td><td>{b.get('omganger', '—')}</td>"
                f"<td>{b.get('fulltreff', '—')}</td>"
                f"<td>{_fmt(float(b.get('innsats', 0)), 0) if b.get('innsats') is not None else '—'} kr</td>"
                f"<td>{_fmt(float(b.get('utbetaling', 0)), 0) if b.get('utbetaling') is not None else '—'} kr</td>"
                f"<td>{f'{roi*100:.1f} %' if isinstance(roi, (int, float)) else '—'}</td></tr>\n"
            )
        back_html = (
            "<table><tr><th>Strategi</th><th>Omganger</th><th>Fulltreff</th>"
            "<th>Simulert innsats</th><th>Simulert utbetaling (kun fulltreff)</th><th>ROI</th></tr>"
            + rows + "</table>"
            "<p><small>Kun fulltreff-utbetaling er modellert (delutdelinger utelatt → konservativt). "
            "Modell og kontroll fikk samme 50 kr-budsjett per omgang.</small></p>"
        )
    paper_rows = ""
    paper_summary = ""
    paper_path = ROOT / "reports" / "papirhandel.jsonl"
    if paper_path.exists():
        records = []
        for line in paper_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        settled = [r for r in records if r.get("status") == "avregnet"]
        if records:
            stake = sum(float(r.get("innsats_simulert_kr") or 0) for r in records)
            payout = sum(float(r.get("utbetaling_simulert_kr") or 0) for r in settled)
            hits = sum(1 for r in settled if r.get("treff"))
            paper_summary = (
                f"<p><strong>Papir-sammendrag:</strong> {len(records)} runde(r) totalt, "
                f"{len(settled)} avregnet, {hits} fulltreff. Simulert innsats "
                f"{stake:,.0f} kr, simulert utbetaling (kun fulltreff) {payout:,.0f} kr, "
                f"simulert resultat {payout - stake:,.0f} kr.</p>\n"
            )
        for r in records:
            status = r.get("status", "frosset")
            paper_rows += (
                f"<tr><td>{html.escape(str(r.get('runde', '')))}</td>"
                f"<td>{html.escape(str(r.get('frosset', '')))}</td>"
                f"<td>{html.escape(str(r.get('innsats_simulert_kr', '')))}</td>"
                f"<td>{html.escape(str(r.get('utbetaling_simulert_kr', '')))}</td>"
                f"<td>{html.escape(status)}</td></tr>\n"
            )
    paper_html = (
        paper_summary
        + "<table><tr><th>Omgang</th><th>Prognose frosset</th><th>Sim. innsats</th>"
        "<th>Sim. utbetaling</th><th>Status</th></tr>" + paper_rows + "</table>"
        if paper_rows else "<p>Ingen frosne papirprognoser ennå. Klokken starter ved første frosne omgang; konklusjon krever minst 8 uker.</p>"
    )
    auto_log_html = ""
    auto_path = ROOT / "reports" / "auto_log.jsonl"
    if auto_path.exists():
        lines = [x for x in auto_path.read_text(encoding="utf-8").splitlines() if x.strip()]
        if lines:
            try:
                last = json.loads(lines[-1])
                auto_log_html = (
                    "<p><small>Siste auto-kjøring: "
                    + html.escape(str(last.get("tid", "")))
                    + f" — avregnet {len(last.get('avregnet', []))}, "
                    f"frosset {len(last.get('frosset', []))}, "
                    f"hoppet over {len(last.get('hoppet_over', []))}.</small></p>\n  "
                )
            except json.JSONDecodeError:
                auto_log_html = ""
    return f"""<!DOCTYPE html>
<html lang="nb">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hesteløp — norsk travmodell, kun papirhandel</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 0; line-height: 1.55; }}
  main {{ max-width: 880px; margin: 0 auto; padding: 24px 18px 64px; }}
  h1 {{ font-size: 1.9rem; margin-bottom: 4px; }}
  .badge {{ display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: .82rem; font-weight: 700; background: #14532d; color: #dcfce7; }}
  .badge.warn {{ background: #713f12; color: #fef3c7; }}
  table {{ border-collapse: collapse; width: 100%; margin: 12px 0; font-size: .95rem; }}
  th, td {{ border: 1px solid #8886; padding: 6px 8px; text-align: left; }}
  .card {{ border: 1px solid #8886; border-radius: 10px; padding: 14px 16px; margin: 14px 0; }}
  small {{ opacity: .78; }}
  a {{ color: inherit; }}
</style>
</head>
<body>
<main>
  <span class="badge">PAPIRHANDEL — INGEN EKTE PENGER</span>
  <span class="badge warn">18+ · SIMULERING</span>
  <h1>Hesteløp — norsk travmodell</h1>
  <p>Statistisk modell for norsk trav (Norsk Rikstoto, V65/V75) testet ærlig mot
  markedet: historiske data → seierssannsynligheter → simulerte V-systemer →
  papirhandel med prognoser frosset før spillstopp. Målet er å bevise eller
  avkrefte en kant mot poolprosenten.</p>

  <div class="card">
    <h2>Historien som startet det</h2>
    <p>I desember 2026 vant en student fra Västra Götaland over én million SEK på
    V75 på Åby med 38 SEK, basert på en statistisk Excel-mal laget med AI-hjelp.
    Men 54,27 systemer traff 7 rette den dagen, og ingen vet om malen slår markedet
    over tid — en enkeltvinst er overlevelsesbias, ikke bevis.</p>
    <p><small>Kilder:
      <a href="https://www.aftonbladet.se/sportbladet/trav365/a/R19we2/storvinster-v75-mannen-vann-en-miljon-med-hjalp-av-ai">Aftonbladet</a>,
      <a href="https://nyheter24.se/nyheter/inrikes/1537628-satsade-38-kronor-pa-v75-vann-en-miljon-med-hjalp-av-ai">Nyheter24</a>,
      <a href="https://travet.dk/ai-i-travsporten-milliongevinst/">Travet.dk</a></small></p>
  </div>

  <h2>Modell vs. marked (tidsbasert holdout)</h2>
  {gate_html}
  <table><tr><th>Modell</th><th>Log-loss ↓</th><th>Brier ↓</th><th>Topp1-andel</th></tr>
  {modell_rows}</table>
  <p><small>«Marked» er normalisert tote-implied fra sluttodds (proxy — poolprosent
  finnes ikke i Rikstotos åpne API). Modeller uten «marked» i navnet bruker kun
  historikk-features og kan brukes før start uten odds.</small></p>

  <h2>Backtest med simulert spill (50 kr/omgang)</h2>
  {back_html}

  <h2>Papirhandel uke for uke</h2>
  {paper_html}

  <h2>Metode og regler</h2>
  <ul>
    <li><strong>Ingen ekte penger i v1.</strong> Systemet har ingen kodevei for
    spillplassering og ingen konto-tilkobling.</li>
    <li>Data: Rikstotos åpne resultater-API (egen innsamling, lav hastighet).
    Features er punkt-i-tid: kun starter før det aktuelle løpet telles.</li>
    <li>Tidsbasert split (aldri random shuffle); prognoser fryses før spillstopp.</li>
    <li>Konklusjon krever minst 8 uker papirhandel.</li>
    <li>Datakilde-beslutning og publiseringsgrenser:
    <a href="datakilde-beslutning.md">datakilde-beslutning.md</a></li>
  </ul>

  {auto_log_html}
  <p><small>Sist oppdatert {now} (Europe/Oslo) · Kode:
  <a href="https://github.com/kenkri3/hestelop">github.com/kenkri3/hestelop</a> ·
  Dette er simulering og analyse, ikke spilltips. Ingen gevinstgaranti.</small></p>
</main>
</body>
</html>
"""


def write_side() -> Path:
    out = ROOT / "docs" / "index.html"
    out.write_text(render(), encoding="utf-8")
    return out
