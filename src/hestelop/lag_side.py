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


_UKEDAG = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]
_MAANED = ["januar", "februar", "mars", "april", "mai", "juni",
           "juli", "august", "september", "oktober", "november", "desember"]
_BANE_NAVN = {
    "bjerke": "Bjerke", "jarlsberg": "Jarlsberg", "forus": "Forus",
    "momarken": "Momarken", "klosterskogen": "Klosterskogen",
    "bergen": "Bergen", "biri": "Biri", "sorlandet": "Sørlandet", "harstad": "Harstad",
}


def _nb_dato(iso: str) -> str:
    try:
        d = datetime.fromisoformat(iso).date()
    except ValueError:
        return iso
    return f"{_UKEDAG[d.weekday()]} {d.day}. {_MAANED[d.month - 1]}"


def _next_record():
    """(dato_iso, slug, produkt, record) for neste frosne omgang, eller None."""
    path = ROOT / "reports" / "papirhandel.jsonl"
    records = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    today = datetime.now(ZoneInfo("Europe/Oslo")).date().isoformat()
    future = []
    for r in records:
        parts = str(r.get("runde", "")).split(":")
        if len(parts) == 3 and r.get("status") == "frosset" and parts[1] >= today:
            future.append((parts[1], parts[0], parts[2], r))
    if not future:
        return None
    future.sort(key=lambda x: x[0])
    return future[0]


def _gevinst_html(nxt, stats: dict) -> str:
    """«Hva kan du vinne?» — historiske tall + sjanse + kalkulator."""
    if not stats:
        return ""
    produkt = nxt[2] if nxt else "V65"
    st = stats.get(produkt) or stats.get("V65") or {}
    if not st:
        return ""
    rec = nxt[3] if nxt else {}
    # Sjanse for kun topphestene: produkt av beste sannsynlighet per løp.
    p_top = None
    starters = rec.get("startere") or []
    if starters:
        by_leg: dict = {}
        for s in starters:
            leg = s.get("leg")
            p = float(s.get("modell_sannsynlighet") or 0)
            by_leg[leg] = max(by_leg.get(leg, 0), p)
        if by_leg:
            p_top = 1.0
            for p in by_leg.values():
                p_top *= p
    p_sys = rec.get("p_fulltreff_modell")
    pris = rec.get("innsats_simulert_kr") or 48
    radpris = 0.6 if produkt == "V75" else 1.0

    def _pct(p):
        return "—" if p is None else f"{p * 100:.1f} %"

    def _kr(x):
        return f"{x:,.0f} kr".replace(",", " ") if isinstance(x, (int, float)) else "—"

    stats_json = json.dumps({produkt: st})
    script = (
        "<script>\n"
        "var STATS=" + stats_json + "; var PROD='" + produkt + "'; var RADPRIS=" + str(radpris) + ";\n"
        "function calc(){\n"
        " var b=parseFloat(document.getElementById('belop').value)||0;\n"
        " var rader=Math.floor(b/RADPRIS); var s=STATS[PROD]; var out=document.getElementById('calc-out');\n"
        " if(rader<1){ out.textContent='Skriv inn minst '+RADPRIS+' kr for én rad.'; return; }\n"
        " out.textContent='Med '+b+' kr får du plass til ca. '+rader+' rad(er). Hvis én av radene treffer alle løpene, er typisk utbetaling ca. '+Math.round(s.median_kr).toLocaleString('nb-NO')+' kr (historisk median for '+PROD+'), oftest mellom ca. '+Math.round(s.p25_kr).toLocaleString('nb-NO')+' og '+Math.round(s.p75_kr).toLocaleString('nb-NO')+' kr. Men mest sannsynlig taper du hele beløpet.';\n"
        "}\n"
        "document.getElementById('belop').addEventListener('input', calc); calc();\n"
        "</script>"
    )
    return f"""<h2>Hva kan du vinne – og hvor sannsynlig er det?</h2>
  <p>Kort forklart: Gevinsten kommer fra en felles pott. Når du treffer alle løpene,
  er gevinsten <strong>den samme per treffrad</strong> — uansett om du spiller billig eller dyrt.
  Forskjellen er sjansen: flere hester (gardering) koster mer, men øker sjansen for fulltreff.</p>
  <table><tr><th>Måte å spille på</th><th>Pris</th><th>Sjanse for fulltreff*</th><th>Hvis du treffer alle løpene</th></tr>
  <tr><td>Kun den mest sannsynlige vinneren i hvert løp (1 rad)</td><td>{radpris:g} kr</td><td>ca. {_pct(p_top)}</td><td>Typisk ca. {_kr(st.get('median_kr'))} (historisk)</td></tr>
  <tr><td>Hele systemet vårt (garderer flere hester)</td><td>{pris:g} kr</td><td>ca. {_pct(p_sys)}</td><td>Samme utbetaling per treffrad — flere rader øker sjansen, ikke gevinsten</td></tr></table>
  <p><small>* Datamaskinens eget anslag før start. Sjansene er lave — det er derfor det heter gambling.
  Historisk typisk utbetaling ved fulltreff i {html.escape(produkt)} (fra {st.get('n', '—')} ekte omganger i 2026):
  median {_kr(st.get('median_kr'))}, oftest mellom {_kr(st.get('p25_kr'))} og {_kr(st.get('p75_kr'))}.
  Variasjonen er enorm — noen ganger noen hundre kroner, sjelden hundrevis av tusen. Historikk er ingen garanti.</small></p>
  <div class="card">
    <h3>Prøv selv: hvor mye vil du spille?</h3>
    <label>Beløp i kroner: <input id="belop" type="number" value="{pris:g}" min="0" style="width:90px"></label>
    <p id="calc-out"></p>
    <p><small>Regnestykket bruker historisk median-utbetaling. I praksis avhenger gevinsten av hvor mange andre som treffer.</small></p>
  </div>
  {script}"""


def _neste_omgang_html() -> str:
    """Nybegynnerkort: neste frosne omgang som ferdig system, klar til å kopiere."""
    nxt = _next_record()
    if not nxt:
        return (
            "<h2>Neste omgang</h2><p>Ingen ny omgang er frosset ennå. "
            "Siden oppdateres automatisk hver morgen — kom tilbake i morgen, "
            "så ligger morgendagens forslag her.</p>"
        )
    dato_iso, slug, produkt, rec = nxt
    bane = _BANE_NAVN.get(slug, slug.capitalize())
    system = rec.get("system") or {}
    starters = rec.get("startere") or []
    navn = {(s.get("leg"), s.get("startnummer")): s.get("navn", "") for s in starters}
    beste = {}
    for s in starters:
        leg = s.get("leg")
        if leg not in beste or (s.get("modell_sannsynlighet") or 0) > (
            beste[leg].get("modell_sannsynlighet") or 0
        ):
            beste[leg] = s
    rows = ""
    copy_lines = [f"{produkt} {bane} – {_nb_dato(dato_iso)}"]
    legs_sorted = sorted(system.keys(), key=lambda x: int(x))

    def _cell(leg_idx: int, nr) -> str:
        nm = html.escape(str(navn.get((leg_idx, nr), "")))
        return f"<strong>{nr}</strong> {nm}".strip()

    for leg_idx, leg_key in enumerate(legs_sorted, start=1):
        chosen = system[leg_key]
        copy_lines.append(f"Løp {leg_idx}: {', '.join(str(c) for c in chosen)}")
        top = beste.get(leg_idx, {})
        top_nr = top.get("startnummer") if top else (chosen[0] if chosen else None)
        alt = [c for c in chosen if c != top_nr]
        alt_txt = (
            " &nbsp;·&nbsp; ".join(_cell(leg_idx, c) for c in alt)
            if alt
            else "— (kun én hest valgt)"
        )
        top_txt = _cell(leg_idx, top_nr) if top_nr is not None else "—"
        rows += f"<tr><td>Løp {leg_idx}</td><td>{top_txt}</td><td>{alt_txt}</td></tr>\n"
    pris = rec.get("innsats_simulert_kr")
    copy_lines.append(f"Totalt: {pris:g} kr" if isinstance(pris, (int, float)) else "")
    copy_text = html.escape("\n".join(x for x in copy_lines if x))
    return f"""<h2>Neste omgang: {html.escape(produkt)} på {html.escape(bane)}</h2>
  <p><strong>Når:</strong> {_nb_dato(dato_iso)} · <strong>Spillestopp:</strong> før første løp starter
  (nøyaktig klokkeslett står hos Rikstoto).</p>
  <p>Her er hvem datamaskinen mener du bør satse på, basert på historikken.
  Første kolonne er den mest sannsynlige vinneren i hvert løp. Huk av alle
  hestenumrene du ser i tabellen når du spiller:</p>
  <table><tr><th>Løp</th><th>Mest sannsynlig vinner</th><th>Andre hester i systemet</th></tr>
  {rows}</table>
  <p><strong>Pris:</strong> {f"{pris:g}" if isinstance(pris, (int, float)) else html.escape(str(pris))} kr for hele systemet (48 rader à 1 kr ved V65).</p>
  <button type="button" onclick="navigator.clipboard.writeText(document.getElementById('kopitext').innerText);this.textContent='Kopiert! Lim inn til kompisen din.'">Kopier systemet</button>
  <pre id="kopitext">{copy_text}</pre>
  <p><small>Del gjerne lenken til denne siden med venner som også vil prøve — den oppdateres av seg selv.</small></p>"""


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
    next_html = _neste_omgang_html()
    gevinst_html = _gevinst_html(_next_record(), _load("utbetaling.json") or {})
    return f"""<!DOCTYPE html>
<html lang="nb">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hesteløp — hvem bør du satse på i neste omgang?</title>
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
  .warnbox {{ border: 2px solid #b45309; border-radius: 10px; padding: 12px 16px; margin: 14px 0; background: #b4530918; }}
  pre {{ background: #8882; padding: 10px 12px; border-radius: 8px; overflow-x: auto; font-size: .92rem; }}
  button {{ font-size: 1rem; padding: 8px 14px; border-radius: 8px; cursor: pointer; }}
  dt {{ font-weight: 700; margin-top: 10px; }}
  dd {{ margin: 2px 0 0 0; }}
  small {{ opacity: .78; }}
  a {{ color: inherit; }}
</style>
</head>
<body>
<main>
  <span class="badge">BASERT PÅ EKTE HISTORISKE DATA</span>
  <span class="badge warn">18+ · INGEN GEVINSTGARANTI</span>
  <h1>Hvem bør du satse på i neste omgang?</h1>
  <p>Her ser du hvem datamaskinen mener du bør satse på. Den har lært av tusenvis
  av ekte hesteløp fra Norsk Rikstoto, og siden oppdaterer seg selv hver morgen.
  Du trenger ikke vite noe om hester fra før.</p>

  <div class="warnbox">
    <strong>Viktig og ærlig først:</strong> Forslagene bygger på historikk, men modellen
    vår har <strong>ikke</strong> slått markedet i testene våre. Det er ingen garanti —
    mest sannsynlig taper du det du spiller for.
    Bruk kun små beløp du har råd til å tape — som underholdning, aldri som inntekt.
    18 år. Trenger du eller noen du kjenner hjelp med spillproblemer:
    <a href="https://hjelpelinjen.no">hjelpelinjen.no</a>
  </div>

  {next_html}

  {gevinst_html}

  <h2>Slik spiller du — steg for steg</h2>
  <ol>
    <li>Last ned Rikstoto-appen eller gå til rikstoto.no og logg inn. (Du må være 18 år eller eldre.)</li>
    <li>Finn V65 eller V75 for banen og datoen som står øverst på siden.</li>
    <li>I hvert løp: huk av nøyaktig hestenumrene som står i tabellen over.</li>
    <li>Se at prisen stemmer (48 kroner her). Ikke øk beløpet.</li>
    <li>Betal før spillestopp. Spillestopp er før første løp starter — klokkeslettet står hos Rikstoto.</li>
  </ol>
  <p><small>Merk: Selve spillingen gjør du hos Rikstoto med egen konto og egne penger.
  Denne siden er bare et forslag: vårt eget system er simulert (papir) og spiller aldri for deg.</small></p>

  <h2>Ord du kan møte</h2>
  <dl>
    <dt>V65 / V75</dt><dd>Du velger vinneren i 6 (V65) eller 7 (V75) løp. Treffer du alle, kan du vinne mye. Treffer du nesten alle, får du mindre.</dd>
    <dt>Trav</dt><dd>Hesteløp der hesten trekker en liten vogn med en kusk i. Det er dette vi ser på.</dd>
    <dt>Spiker (banker)</dt><dd>Én hest valgt alene i et løp fordi du er mest sikker på den. I tabellen over er det «mest sannsynlig vinner» hvis det bare står én hest i løpet.</dd>
    <dt>Gardering</dt><dd>Å velge flere hester i et løp, for å ha større sjanse til å treffe. Det koster mer per rad.</dd>
    <dt>System</dt><dd>Alle valgene dine samlet. Prisen er antall rader ganget med radprisen (1 kr per rad i V65).</dd>
    <dt>Poolprosent</dt><dd>Hvor stor andel av alle pengene publikum har spilt på hver hest. Favoritten har høyest prosent.</dd>
    <dt>Strykninger</dt><dd>Hest som har meldt forfall og ikke starter. Da velger du en annen hest i stedet.</dd>
    <dt>Utbetaling</dt><dd>Det du får hvis du treffer alle løpene. Hvor stor den er avhenger av hvor mange andre som også traff.</dd>
  </dl>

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

  <h2>Slik har forslagene gått så langt</h2>
  <p><small>For å se hvordan forslagene gjør det over tid, tester vi dem med oppdiktede penger (simulering) i bakgrunnen. Det er bare en test — selve forslaget til deg er det samme.</small></p>
  {paper_html}

  <h2>Metode og regler</h2>
  <ul>
    <li>Vi tester forslagene med oppdiktede penger for å se hvordan de gjør det
    over tid. Systemet plasserer aldri spill for deg og har ingen konto-tilkobling.</li>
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
  Forslagene er basert på historikk, men ingen garanti for gevinst. 18+</small></p>
</main>
</body>
</html>
"""


def write_side() -> Path:
    out = ROOT / "docs" / "index.html"
    out.write_text(render(), encoding="utf-8")
    return out
