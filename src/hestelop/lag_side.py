"""Generer docs/index.html (GitHub Pages) fra reports/*.json. Statisk, ingen server."""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .backtest import RADPRIS_KR

ROOT = Path(__file__).resolve().parents[2]

_UKEDAG = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]
_MAANED = ["januar", "februar", "mars", "april", "mai", "juni",
           "juli", "august", "september", "oktober", "november", "desember"]
_BANE_NAVN = {
    "bjerke": "Bjerke", "jarlsberg": "Jarlsberg", "forus": "Forus",
    "momarken": "Momarken", "klosterskogen": "Klosterskogen",
    "bergen": "Bergen", "biri": "Biri", "sorlandet": "Sørlandet", "harstad": "Harstad",
}
_MODELL_NAVN = {
    "marked": "Marked (favorittene)",
    "logistikk_form": "Logistikk: form",
    "logistikk_form_marked": "Logistikk: form + marked",
    "gb_form": "Form",
    "gb_form_marked": "Form + marked",
}


def _visningsprodukt(produkt: str) -> str:
    """V65-rundene spiller vi som V6: 6 rette betaler dobbelt, 5 rette faller bort."""
    return "V6" if str(produkt).upper() == "V65" else str(produkt)


FAVICON = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
    "%3Crect width='32' height='32' rx='7' fill='%230f5132'/%3E"
    "%3Ctext x='16' y='22' font-size='17' text-anchor='middle' fill='%23fff' "
    "font-family='system-ui,sans-serif'%3EH%3C/text%3E%3C/svg%3E"
)

_COPY_JS = """
(function(){
  var b=document.getElementById('kopier');
  if(!b) return;
  var pre=document.getElementById('kopitext');
  var status=document.getElementById('kopiert');
  if(!pre||!status) return;
  function fallback(){
    try{
      var r=document.createRange(); r.selectNodeContents(pre);
      var s=window.getSelection(); s.removeAllRanges(); s.addRange(r);
    }catch(e){}
    status.textContent='Kunne ikke kopiere automatisk. Teksten er markert — trykk og hold for å kopiere.';
  }
  b.addEventListener('click', function(){
    var tekst=pre.innerText;
    if(navigator.clipboard && navigator.clipboard.writeText){
      navigator.clipboard.writeText(tekst).then(function(){
        status.textContent='Kopiert! Lim inn til kompisen din.';
        b.textContent='Kopiert!';
        setTimeout(function(){ b.textContent='Kopier systemet'; }, 2500);
      }, fallback);
    } else { fallback(); }
  });
})();
"""


def _load(name: str, default=None):
    p = ROOT / "reports" / name
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return default


def _no(x, digits=4):
    """Tall med norsk komma og ekte minus."""
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "JA" if x else "NEI"
    if isinstance(x, (int, float)):
        s = f"{x:.{digits}f}".replace(".", ",")
        if s.startswith("-"):
            s = "−" + s[1:]
        return s
    return html.escape(str(x))


def _fmt(x, digits=4):  # bakoverkompatibel
    return _no(x, digits)


def _pct_no(x, digits=1, sign=False):
    if not isinstance(x, (int, float)):
        return "—"
    s = f"{x * 100:+.{digits}f}" if sign else f"{x * 100:.{digits}f}"
    s = s.replace(".", ",")
    if s.startswith("-"):
        s = "−" + s[1:]
    return s + " %"


def _kr_no(x):
    if not isinstance(x, (int, float)):
        return "—"
    s = f"{x:,.0f}".replace(",", " ")
    if s.startswith("-"):
        s = "−" + s[1:]
    return s + " kr"


def _tid_nb(iso: str) -> str:
    try:
        d = datetime.fromisoformat(str(iso))
    except ValueError:
        return html.escape(str(iso))
    return d.strftime("%d.%m.%Y kl. %H:%M")


def _dato_kort(iso: str) -> str:
    try:
        d = datetime.fromisoformat(str(iso)).date()
    except ValueError:
        return html.escape(str(iso))
    return d.strftime("%d.%m.%Y")


def _nb_dato(iso: str) -> str:
    try:
        d = datetime.fromisoformat(str(iso)).date()
    except ValueError:
        return html.escape(str(iso))
    return f"{_UKEDAG[d.weekday()]} {d.day}. {_MAANED[d.month - 1]}"


def _dato_range(til_fra) -> str:
    """'2026-09-22'..'2026-12-10' (liste eller streng) på norsk."""
    fra = til = None
    if isinstance(til_fra, (list, tuple)) and len(til_fra) >= 2:
        fra, til = til_fra[0], til_fra[1]
    elif isinstance(til_fra, str) and ".." in til_fra:
        fra, til = til_fra.split("..", 1)
    if not fra or not til:
        return html.escape(str(til_fra))
    try:
        a = datetime.fromisoformat(str(fra)).date()
        b = datetime.fromisoformat(str(til)).date()
    except ValueError:
        return html.escape(str(til_fra))
    av = f"{a.day}. {_MAANED[a.month - 1]}"
    bv = f"{b.day}. {_MAANED[b.month - 1]} {b.year}"
    if a.year != b.year:
        av += f" {a.year}"
    return f"{av}–{bv}"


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


def _equity_svg(series: list[float]) -> str:
    """SVG-kurve for kumulativt simulert resultat over tid, lesbar på mobil."""
    if not series:
        return ""
    w, h, pad = 720, 230, 42
    vals = [0.0] + list(series)
    lo = min(min(vals), 0.0)
    hi = max(max(vals), 0.0)
    if hi == lo:
        hi = lo + 1.0

    def X(i: int) -> float:
        return pad + i * (w - 2 * pad) / max(1, len(vals) - 1)

    def Y(v: float) -> float:
        return h - pad - (v - lo) * (h - 2 * pad) / (hi - lo)

    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals))
    zero_y = Y(0.0)
    last = series[-1]
    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" '
        f'aria-label="Utvikling i simulert resultat over tid. Nå {_kr_no(last)}, '
        f'beste {_kr_no(hi)}, dårligste {_kr_no(lo)}.">'
        f'<line x1="{pad}" y1="{zero_y:.1f}" x2="{w - pad}" y2="{zero_y:.1f}" '
        f'stroke="#888" stroke-width="1" stroke-dasharray="5 4"/>'
        f'<polyline points="{pts}" fill="none" stroke="#16a34a" stroke-width="3"/>'
        f'<text x="{pad}" y="{h - 8}" font-size="20" fill="currentColor">Start</text>'
        f'<text x="{w - pad - 150}" y="{h - 8}" font-size="20" fill="currentColor">Nå: {_kr_no(last)}</text>'
        f'<text x="{pad}" y="26" font-size="20" fill="currentColor">Best: {_kr_no(hi)}</text>'
        f'<text x="{w - pad - 170}" y="26" font-size="20" fill="currentColor">Dårligst: {_kr_no(lo)}</text>'
        f"</svg>"
    )


def _gevinst_html(nxt, stats: dict) -> str:
    """«Hva kan du vinne?» — historiske tall + sjanse + kalkulator."""
    if not stats:
        return ""
    produkt = nxt[2] if nxt else "V65"
    visning = _visningsprodukt(produkt)
    st = stats.get(visning) or stats.get(produkt) or {}
    if not st and visning == "V6":
        base = stats.get("V65")
        if base:
            st = {
                **base,
                "median_kr": base["median_kr"] * 2,
                "p25_kr": base["p25_kr"] * 2,
                "p75_kr": base["p75_kr"] * 2,
            }
    if not st:
        return ""
    rec = nxt[3] if nxt else {}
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
    radpris = RADPRIS_KR.get(produkt, 1.0)

    stats_json = json.dumps({visning: st})
    script = (
        "<script>\n"
        "var STATS=" + stats_json + "; var PROD='" + visning + "'; var RADPRIS=" + str(radpris) + ";\n"
        "function calc(){\n"
        " var b=parseFloat(document.getElementById('belop').value)||0;\n"
        " var rader=Math.floor(b/RADPRIS); var s=STATS[PROD]; var out=document.getElementById('calc-out');\n"
        " if(rader<1){ out.textContent='Skriv inn minst '+RADPRIS+' kr for én rad.'; return; }\n"
        " out.textContent='Med '+b+' kr får du plass til ca. '+rader+' rad(er). Hvis én av radene treffer alle løpene, er typisk utbetaling ca. '+Math.round(s.median_kr).toLocaleString('nb-NO')+' kr (historisk median for '+PROD+'), oftest mellom ca. '+Math.round(s.p25_kr).toLocaleString('nb-NO')+' og '+Math.round(s.p75_kr).toLocaleString('nb-NO')+' kr. Men mest sannsynlig taper du hele beløpet.';\n"
        "}\n"
        "document.getElementById('belop').addEventListener('input', calc); calc();\n"
        "</script>"
    )
    return f"""<section id="gevinst">
  <h2>Hva kan du vinne – og hvor sannsynlig er det?</h2>
  <p>Gevinsten kommer fra en felles pott. Når du treffer alle løpene, er gevinsten
  <strong>den samme per treffrad</strong> — uansett om du spiller billig eller dyrt.
  Flere hester (gardering) koster mer, men øker sjansen for fulltreff.</p>
  <table class="stack">
    <thead><tr><th scope="col">Måte å spille på</th><th scope="col">Pris</th><th scope="col">Sjanse*</th><th scope="col">Ved fulltreff</th></tr></thead>
    <tbody>
    <tr><td data-label="Måte å spille på">Kun den mest sannsynlige vinneren i hvert løp (1 rad)</td><td data-label="Pris">{_no(radpris, 2)} kr</td><td data-label="Sjanse">ca. {_pct_no(p_top)}</td><td data-label="Ved fulltreff">Typisk ca. {_kr_no(st.get('median_kr'))} (historisk)</td></tr>
    <tr><td data-label="Måte å spille på">Hele systemet vårt (garderer flere hester)</td><td data-label="Pris">{_no(pris, 2)} kr</td><td data-label="Sjanse">ca. {_pct_no(p_sys)}</td><td data-label="Ved fulltreff">Samme utbetaling per treffrad — flere rader øker sjansen, ikke gevinsten</td></tr>
    </tbody>
  </table>
  <p><small>* Datamaskinens eget anslag før start. Historisk typisk utbetaling ved fulltreff i {html.escape(visning)}
  (fra {st.get('n', '—')} omganger i 2026): median {_kr_no(st.get('median_kr'))}, oftest mellom
  {_kr_no(st.get('p25_kr'))} og {_kr_no(st.get('p75_kr'))}. Historikk er ingen garanti.</small></p>
  {('<p><small>V6: Du gir avkall på utbetaling for 5 rette. Treffer du alle seks, betaler V6 det dobbelte av vanlig V65. '
    'Huk av «Jeg spiller V6» i Rikstoto-appen.</small></p>') if visning == 'V6' else ''}
  <div class="card">
    <h3>Prøv selv: hvor mye vil du spille?</h3>
    <label for="belop">Beløp i kroner:</label>
    <input id="belop" type="number" inputmode="numeric" value="{_no(pris, 0)}" min="0">
    <p id="calc-out" aria-live="polite"></p>
    <p><small>Regnestykket bruker historisk median-utbetaling. I praksis avhenger gevinsten av hvor mange andre som treffer.</small></p>
  </div>
  {script}
</section>"""


def _neste_omgang_html() -> str:
    """Neste frosne omgang som ferdig system, klar til å kopiere."""
    nxt = _next_record()
    if not nxt:
        return (
            "<p>Ingen ny omgang er frosset ennå. Siden oppdateres automatisk hver morgen — "
            "kom tilbake i morgen, så ligger morgendagens forslag her.</p>"
        )
    dato_iso, slug, produkt, rec = nxt
    visning = _visningsprodukt(produkt)
    bane = _BANE_NAVN.get(slug, slug.capitalize())
    system = rec.get("system") or {}
    starters = rec.get("startere") or []
    navn = {(s.get("leg"), s.get("startnummer")): s.get("navn", "") for s in starters}
    pool_by = {(s.get("leg"), s.get("startnummer")): s.get("pool_pct") for s in starters}
    beste = {}
    favoritt = {}
    for s in starters:
        leg = s.get("leg")
        if leg not in beste or (s.get("modell_sannsynlighet") or 0) > (
            beste[leg].get("modell_sannsynlighet") or 0
        ):
            beste[leg] = s
        if leg not in favoritt or (s.get("pool_pct") or 0) > (favoritt[leg].get("pool_pct") or 0):
            favoritt[leg] = s
    rows = ""
    copy_lines = [f"{visning} {bane} – {_nb_dato(dato_iso)}"]
    legs_sorted = sorted(system.keys(), key=lambda x: int(x))
    samme_som_favoritt = 0

    def _cell(leg_idx: int, nr) -> str:
        nm = html.escape(str(navn.get((leg_idx, nr), "")))
        return f"<strong>{nr}</strong> {nm}".strip()

    def _pool(leg_idx: int, nr) -> str:
        p = pool_by.get((leg_idx, nr)) or 0
        return f" <small>({_no(p, 0)} %)</small>" if p else ""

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
        top_txt = (_cell(leg_idx, top_nr) + _pool(leg_idx, top_nr)) if top_nr is not None else "—"
        fav = favoritt.get(leg_idx, {})
        fav_nr = fav.get("startnummer")
        if fav_nr is not None and top_nr == fav_nr:
            samme_som_favoritt += 1
            fav_txt = "Ja"
        elif fav_nr is not None:
            fav_txt = f"Nei — {fav_nr} er favoritt"
        else:
            fav_txt = "—"
        rows += (
            f"<tr><td data-label=\"Løp\">Løp {leg_idx}</td>"
            f"<td data-label=\"Mest sannsynlig vinner\">{top_txt}</td>"
            f"<td data-label=\"Andre hester\">{alt_txt}</td>"
            f"<td data-label=\"Samme som favoritt\">{fav_txt}</td></tr>\n"
        )
    pris = rec.get("innsats_simulert_kr")
    antall_rader = int(rec.get("antall_rader") or 0)
    radpris = RADPRIS_KR.get(produkt, 1.0)
    copy_lines.append(f"Totalt: {_no(pris, 0)} kr" if isinstance(pris, (int, float)) else "")
    copy_text = html.escape("\n".join(x for x in copy_lines if x))
    antall_loep = len(legs_sorted)
    pris_txt = _no(pris, 0) if isinstance(pris, (int, float)) else html.escape(str(pris))
    return f"""<div class="card hero">
  <p class="eyebrow">Neste omgang</p>
  <h2>{html.escape(visning)} på {html.escape(bane)}</h2>
  <p><strong>Når:</strong> {_nb_dato(dato_iso)} · <strong>Spillestopp:</strong> før første løp starter
  (nøyaktig klokkeslett står hos Rikstoto).</p>
  <p><strong>Pris:</strong> {pris_txt} kr for hele systemet ({antall_rader} rader à {_no(radpris, 2)} kr i {html.escape(visning)}).</p>
  {('<p><strong>V6:</strong> velg V65-kupongen og huk av «Jeg spiller V6». Da betaler 6 rette dobbelt og 5 rette ingenting.</p>') if visning == 'V6' else ''}
  <button class="btn" id="kopier" type="button">Kopier systemet</button>
  <p class="statusline" id="kopiert" role="status" aria-live="polite"></p>
  <pre id="kopitext">{copy_text}</pre>
  <p><small><strong>Viktig nyanse:</strong> i {samme_som_favoritt} av {antall_loep} løp er vårt toppvalg
  den samme hesten som publikums favoritt. Der tilfører vi ingen informasjon utover markedet
  — se kolonnen «Samme som favoritt».</small></p>
  <p><small>Huk av tallene i kolonnene <strong>Mest sannsynlig vinner</strong> og
  <strong>Andre hester</strong> når du spiller. Løp-tallet og favoritt-tallet er ikke hester du skal velge.</small></p>
  <table class="stack">
    <thead><tr><th scope="col">Løp</th><th scope="col">Mest sannsynlig vinner</th><th scope="col">Andre hester</th><th scope="col">Samme som favoritt</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <p><small>Del gjerne lenken til denne siden med venner som også vil prøve — den oppdateres av seg selv.</small></p>
</div>"""


def render() -> str:
    metrics = _load("metrics.json")
    back = _load("backtest.json")
    now = datetime.now(ZoneInfo("Europe/Oslo")).strftime("%d.%m.%Y kl. %H:%M")
    nxt = _next_record()
    if nxt:
        dato_iso, slug, produkt, rec = nxt
        visning = _visningsprodukt(produkt)
        bane = _BANE_NAVN.get(slug, slug.capitalize())
        page_title = f"Neste {visning}: {bane} {_dato_kort(dato_iso)} – Hesteløp"
        page_desc = (
            f"Modellens forslag til {visning} på {bane} {_nb_dato(dato_iso)}: "
            "systemet, prisen og hvordan du spiller. Modellen har ikke slått markedet; 18+."
        )
        h1 = f"Neste {visning}: modellens forslag"
    else:
        page_title = "Hesteløp – norsk travmodell (papir)"
        page_desc = "Neste omgang kommer her. Modellen har ikke slått markedet i testene; 18+."
        h1 = "Hesteløp – modellens forslag"

    modell_rows = ""
    gate_html = "<p>Modell-evaluering (fase 3) er ikke kjørt ennå.</p>"
    if metrics:
        rows = ""
        for name, m in metrics.get("modeller", {}).items():
            label = _MODELL_NAVN.get(name, name)
            rows += (
                f"<tr><td data-label=\"Modell\">{html.escape(label)}</td>"
                f"<td data-label=\"Log-loss\">{_no(m.get('log_loss'), 4)}</td>"
                f"<td data-label=\"Brier\">{_no(m.get('brier'), 4)}</td>"
                f"<td data-label=\"Topp1-andel\">{_no(m.get('topp1_andel'), 3)}</td></tr>\n"
            )
        modell_rows = (
            "<table class=\"stack\"><thead><tr><th scope=\"col\">Modell</th><th scope=\"col\">Log-loss ↓</th>"
            "<th scope=\"col\">Brier ↓</th><th scope=\"col\">Topp1-andel</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>"
        )
        g = metrics.get("gate3", {})
        verdict = "Passert" if g.get("passert") else "Ikke passert"
        holdout = _dato_range(metrics.get("test_fra_til"))
        gate_html = (
            f"<p><strong>Gate 3:</strong> {html.escape(str(g.get('kriterium', '')))} — "
            f"<strong>{verdict}</strong> (margin {_no(g.get('margin_log_loss'), 4)} i log-loss). "
            f"Holdout: {holdout}, "
            f"{metrics.get('test_rader', '—')} startere i {metrics.get('modeller', {}).get('marked', {}).get('n_loep', '—')} løp.</p>"
            "<p><strong>Gate 3b (v2):</strong> <em>under test</em> — to armer fryses nå "
            "(marked og form) og avgjøres først når minst 8 uker er avregnet. "
            'Kriteriet ble skrevet <a href="gates.md">før første to-armede frysing</a> '
            "og kan ikke flyttes i etterkant.</p>"
        )
    back_html = "<p>Backtest (fase 4) er ikke kjørt ennå.</p>"
    if back:
        def _linje(tittel: str, b: dict) -> str:
            roi = b.get("roi")
            roi_txt = _pct_no(roi, 1, sign=True) if isinstance(roi, (int, float)) else "—"
            return (
                f"<p><strong>{html.escape(tittel)}:</strong> {b.get('fulltreff', '—')} fulltreff "
                f"av {b.get('omganger', '—')} omganger — spilt "
                f"{_kr_no(float(b.get('innsats', 0))) if b.get('innsats') is not None else '—'}, "
                f"vant {_kr_no(float(b.get('utbetaling', 0))) if b.get('utbetaling') is not None else '—'} "
                f"(resultat {roi_txt}).</p>\n"
            )

        back_html = (
            _linje("Modellen", back.get("modell", {}))
            + _linje("Marked-kontrollen (kun favorittene)", back.get("kontroll_marked", {}))
            + "<p><small>Kun fulltreff-utbetaling er modellert (delutdelinger utelatt → konservativt). "
            "Modell og kontroll fikk samme 50 kr-budsjett per omgang.</small></p>"
        )

    paper_rows = ""
    paper_summary = ""
    paper_chart = ""
    paper_tiles = ""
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

        def _round_date(r):
            parts = str(r.get("runde", "")).split(":")
            return parts[1] if len(parts) == 3 else ""

        records.sort(key=_round_date)
        settled = [r for r in records if r.get("status") == "avregnet"]
        if records:
            stake_settled = sum(float(r.get("innsats_simulert_kr") or 0) for r in settled)
            payout = sum(float(r.get("utbetaling_simulert_kr") or 0) for r in settled)
            hits = sum(1 for r in settled if r.get("treff"))
            result = payout - stake_settled
            n_av = len(settled)
            n_tot = len(records)
            paper_summary = (
                f"<p><strong>Sammendrag:</strong> {n_av} av {n_tot} omganger avregnet, "
                f"{hits} fulltreff. Spilt i testen: {_kr_no(stake_settled)}, "
                f"vunnet tilbake: {_kr_no(payout)}, resultat: <strong>{_kr_no(result)}</strong>"
                + (f" ({_pct_no(payout / stake_settled - 1, 1, sign=True)})." if stake_settled else ".")
                + " Fremtidige omganger venter fortsatt på løpene.</p>\n"
            )
            paper_tiles = (
                "<div class=\"tiles\">"
                f"<div class=\"tile\"><div class=\"k\">Avregnet</div><div class=\"v\">{n_av} av {n_tot}</div></div>"
                f"<div class=\"tile\"><div class=\"k\">Fulltreff</div><div class=\"v\">{hits}</div></div>"
                f"<div class=\"tile\"><div class=\"k\">Spilt (test)</div><div class=\"v\">{_kr_no(stake_settled)}</div></div>"
                f"<div class=\"tile\"><div class=\"k\">Resultat</div><div class=\"v\">{_kr_no(result)}</div></div>"
                "</div>\n"
            )
            series = []
            running = 0.0
            for r in settled:
                running += float(r.get("utbetaling_simulert_kr") or 0) - float(
                    r.get("innsats_simulert_kr") or 0
                )
                series.append(running)
            if len(series) >= 4:
                paper_chart = (
                    "<h3>Utvikling over tid</h3>"
                    + _equity_svg(series)
                    + "<p><small>Kurven viser samlet simulert resultat etter hver avregnede omgang. "
                    "Starter på 0.</small></p>"
                )
            elif series:
                paper_chart = (
                    "<div class=\"stripe\">"
                    f"<span>Start: 0 kr</span><span>Nå: <strong>{_kr_no(series[-1])}</strong></span>"
                    "</div>"
                    "<p><small>Utviklingskurven vises når minst fire omganger er avregnet.</small></p>"
                )
            else:
                paper_chart = (
                    "<p><small>Ingen avregnede omganger ennå — resultatene dukker opp her "
                    "så snart første omgang er ferdig og avregnet.</small></p>"
                )
        for r in records:
            parts = str(r.get("runde", "")).split(":")
            omgang = (
                f"{_visningsprodukt(parts[2])} {_BANE_NAVN.get(parts[0], parts[0].capitalize())} {_nb_dato(parts[1])}"
                if len(parts) == 3 else str(r.get("runde", ""))
            )
            system = r.get("system") or {}
            vaare = " · ".join(
                f"L{i}: {','.join(str(x) for x in system[k])}"
                for i, k in enumerate(sorted(system.keys(), key=lambda x: int(x)), start=1)
            )
            armer = r.get("armer") or {}
            if r.get("status") == "avregnet":
                pv = r.get("produkt_vinnere")
                if pv:
                    faktiske = ", ".join(str(x) for x in pv)
                elif r.get("vinnere"):
                    faktiske = ", ".join(
                        str(r["vinnere"][k]) for k in sorted(r["vinnere"].keys(), key=lambda x: int(x))
                    )
                else:
                    faktiske = "—"
                if armer:
                    deler = []
                    for navn, arm in armer.items():
                        if arm.get("treff"):
                            deler.append(
                                f"<strong>{html.escape(navn)}: fulltreff +{_kr_no(float(arm.get('utbetaling_simulert_kr') or 0))}</strong>"
                            )
                        else:
                            deler.append(
                                f"{html.escape(navn)}: 0 kr (spilt {_kr_no(float(arm.get('innsats_simulert_kr') or 0))})"
                            )
                    resultat = "<br>".join(deler)
                else:
                    resultat = (
                        f"<strong>Fulltreff! +{_kr_no(float(r.get('utbetaling_simulert_kr') or 0))}</strong>"
                        if r.get("treff")
                        else f"0 kr (innsats {_kr_no(float(r.get('innsats_simulert_kr') or 0))} tapt i testen)"
                    )
            else:
                faktiske = "Venter på løpene"
                resultat = "Venter"
            paper_rows += (
                f"<tr><td data-label=\"Omgang\">{html.escape(omgang)}</td>"
                f"<td data-label=\"Våre hester\">{html.escape(vaare)}</td>"
                f"<td data-label=\"Vinnere\">{html.escape(faktiske)}</td>"
                f"<td data-label=\"Resultat\">{resultat}</td></tr>\n"
            )
    paper_html = (
        paper_tiles
        + paper_summary
        + paper_chart
        + "<p><small>To armer testes side om side: <strong>marked</strong> (historikk + hvem "
        "publikum spiller på) og <strong>form</strong> (kun historikk, ingen marked). "
        "Form-armen er den som kan vise om våre egne data tilfører noe. Se "
        '<a href="gates.md">gates.md</a> (Gate 3b).</small></p>'
        + "<table class=\"stack\"><thead><tr><th scope=\"col\">Omgang</th><th scope=\"col\">Våre hester</th>"
        "<th scope=\"col\">Vinnere</th><th scope=\"col\">Resultat</th></tr></thead><tbody>"
        + paper_rows + "</tbody></table>"
        if paper_rows else "<p>Ingen frosne forslag ennå. Første forslag kommer hit automatisk.</p>"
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
                    + html.escape(_tid_nb(last.get("tid", "")))
                    + f" — avregnet {len(last.get('avregnet', []))}, "
                    f"frosset {len(last.get('frosset', []))}, "
                    f"hoppet over {len(last.get('hoppet_over', []))}.</small></p>\n  "
                )
            except json.JSONDecodeError:
                auto_log_html = ""
    next_html = _neste_omgang_html()
    gevinst_html = _gevinst_html(nxt, _load("utbetaling.json") or {})
    return f"""<!DOCTYPE html>
<html lang="nb">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(page_title)}</title>
<meta name="description" content="{html.escape(page_desc)}">
<meta property="og:title" content="{html.escape(page_title)}">
<meta property="og:description" content="{html.escape(page_desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="https://kenkri3.github.io/hestelop/">
<meta name="theme-color" content="#0f5132">
<link rel="icon" href="{FAVICON}">
<style>
  :root {{
    color-scheme: light;
    --bg: #f6f7f5;
    --surface: #ffffff;
    --ink: #17201a;
    --muted: #5b665e;
    --line: #d9ded9;
    --primary: #0f5132;
    --primary-ink: #ffffff;
    --warn: #9a3412;
    --warn-bg: #fff4e6;
    --radius: 12px;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      color-scheme: dark;
      --bg: #0f1210;
      --surface: #171b18;
      --ink: #e8ece8;
      --muted: #a9b3ab;
      --line: #2b332c;
      --primary: #34c07a;
      --primary-ink: #06210f;
      --warn: #ffb37a;
      --warn-bg: #2a1a0e;
    }}
  }}
  * {{ box-sizing: border-box; }}
  html {{ -webkit-text-size-adjust: none; text-size-adjust: none; }}
  html, body {{ overflow-x: hidden; max-width: 100%; }}
  body {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; margin: 0;
         font-size: 16px; line-height: 1.55; color: var(--ink); background: var(--bg);
         -webkit-text-size-adjust: none; text-size-adjust: none; }}
  main {{ max-width: 880px; width: 100%; margin: 0 auto; padding: 16px 14px 64px; }}
  h1 {{ font-size: 30px; line-height: 1.2; letter-spacing: -.01em; margin: 12px 0 6px; }}
  h2 {{ font-size: 22px; line-height: 1.25; margin: 34px 0 10px; }}
  h3 {{ font-size: 18px; line-height: 1.3; margin: 20px 0 8px; }}
  p {{ margin: 0 0 10px; max-width: 68ch; }}
  small {{ font-size: 14px; color: var(--muted); }}
  a {{ color: var(--primary); }}
  .site-header {{ display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 8px 0 12px; }}
  .brand {{ font-weight: 800; font-size: 18px; }}
  .factline {{ font-size: 13px; color: var(--muted); text-align: right; }}
  nav.toc {{ display: flex; flex-wrap: wrap; gap: 4px 14px; padding: 10px 0; border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); font-size: 14px; }}
  nav.toc a {{ text-decoration: none; font-weight: 600; color: var(--muted); }}
  .lede {{ font-size: 17px; }}
  .warn {{ border: 1px solid var(--warn); background: var(--warn-bg); border-radius: var(--radius); padding: 10px 12px; margin: 12px 0; font-size: 14px; }}
  .warn p {{ margin: 0 0 6px; }}
  .warn p:last-child {{ margin-bottom: 0; }}
  .statusline {{ font-size: 14px; color: var(--muted); margin: 6px 0 0; min-height: 1em; }}
  .card {{ background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); padding: 14px 16px; margin: 14px 0; box-shadow: 0 1px 2px rgba(0,0,0,.05); }}
  .card h2 {{ margin-top: 0; }}
  .eyebrow {{ margin: 0 0 2px; font-size: 13px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: var(--primary); }}
  .btn {{ display: block; width: 100%; min-height: 48px; padding: 12px 16px; font-size: 16px; font-weight: 700; border: 0; border-radius: 10px; cursor: pointer; background: var(--primary); color: var(--primary-ink); }}
  .btn:focus-visible {{ outline: 3px solid #7c3aed; outline-offset: 2px; }}
  @media (min-width: 641px) {{ .btn {{ width: auto; min-width: 220px; }} }}
  pre {{ background: var(--surface); border: 1px solid var(--line); padding: 10px 12px; border-radius: 10px; overflow-x: auto; font-size: 14px; line-height: 1.5; color: var(--ink); }}
  table {{ border-collapse: collapse; width: 100%; table-layout: fixed; margin: 12px 0; font-size: 14px; }}
  th, td {{ border-bottom: 1px solid var(--line); padding: 8px; text-align: left; vertical-align: top; overflow-wrap: anywhere; }}
  thead th {{ font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); }}
  tbody tr:nth-child(even) td {{ background: rgba(127,127,127,.06); }}
  aside.note {{ background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); padding: 10px 14px; margin: 12px 0; font-size: 14px; }}
  .tiles {{ display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 8px; margin: 12px 0; }}
  @media (min-width: 641px) {{ .tiles {{ grid-template-columns: repeat(4, minmax(0,1fr)); }} }}
  .tile {{ background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; }}
  .tile .k {{ font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); }}
  .tile .v {{ font-size: 20px; font-weight: 800; line-height: 1.25; }}
  .stripe {{ display: flex; justify-content: space-between; background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; font-size: 15px; margin: 12px 0; }}
  details {{ background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); padding: 10px 14px; margin: 10px 0; }}
  details summary {{ cursor: pointer; font-weight: 700; font-size: 16px; }}
  details[open] summary {{ margin-bottom: 8px; }}
  dl {{ margin: 0; }}
  dt {{ font-weight: 700; margin-top: 10px; }}
  dd {{ margin: 2px 0 0 0; }}
  label {{ font-weight: 600; }}
  input {{ font-size: 16px; min-height: 44px; padding: 6px 10px; margin: 6px 0 4px; width: 120px; border: 1px solid var(--line); border-radius: 8px; background: var(--surface); color: var(--ink); }}
  input:focus-visible {{ outline: 3px solid #7c3aed; outline-offset: 2px; }}
  footer {{ margin-top: 40px; padding-top: 14px; border-top: 1px solid var(--line); font-size: 14px; color: var(--muted); }}
  @media (max-width: 640px) {{
    main {{ padding: 12px 12px 48px; }}
    h1 {{ font-size: 24px; }}
    h2 {{ font-size: 20px; }}
    h3 {{ font-size: 17px; }}
    .tiles {{ grid-template-columns: repeat(2, minmax(0,1fr)); }}
    table.stack {{ display: block; width: 100%; table-layout: auto; }}
    table.stack thead {{ display: none; }}
    table.stack tbody, table.stack tr, table.stack td {{ display: block; width: 100%; }}
    table.stack tr {{ border: 1px solid var(--line); border-radius: 10px; padding: 8px 10px; margin: 0 0 8px; background: var(--surface); }}
    table.stack td {{ border: 0; padding: 2px 0; }}
    table.stack td::before {{ content: attr(data-label) ": "; font-weight: 700; color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .03em; display: block; }}
    table.stack tbody tr:nth-child(even) td {{ background: transparent; }}
  }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; transition: none !important; }} }}
</style>
</head>
<body>
<header class="site-header">
  <span class="brand">Hesteløp</span>
  <span class="factline">Data fra Norsk Rikstoto · 18+ · Papir/simulering</span>
</header>
<nav class="toc" aria-label="Innhold">
  <a href="#neste">Neste omgang</a>
  <a href="#gevinst">Hva kan du vinne</a>
  <a href="#slik">Slik spiller du</a>
  <a href="#resultater">Resultater</a>
  <a href="#om">Om modellen</a>
</nav>
<main>
  <h1>{html.escape(h1)}</h1>
  <p class="lede">Her ser du hvem datamaskinen mener du bør satse på. Den har lært av tusenvis
  av ekte hesteløp fra Norsk Rikstoto, og siden oppdaterer seg selv hver morgen.
  Du trenger ikke vite noe om hester fra før.</p>

  <div class="warn" role="note">
    <p><strong>Viktig og ærlig først:</strong> Modellen har ikke slått markedet i testene våre.
    Det er ingen garanti — mest sannsynlig taper du det du spiller for.</p>
    <p>Bruk kun små beløp du har råd til å tape, som underholdning. Aldri som inntekt. 18 år.
    Trenger du eller noen du kjenner hjelp med spillproblemer:
    <a href="https://hjelpelinjen.no">hjelpelinjen.no</a>.</p>
  </div>
  <p class="statusline">Gate 3 (modellen slår ikke markedet): <strong>Ikke passert</strong> ·
  Gate 3b (v2): <em>under test</em> · Alt er papir/simulering — ingen ekte spill.</p>

  <section id="neste">
  {next_html}
  </section>

  <section id="slik">
  <h2>Slik spiller du — steg for steg</h2>
  <ol>
    <li>Last ned Rikstoto-appen eller gå til rikstoto.no og logg inn. (Du må være 18 år eller eldre.)</li>
    <li>Finn banen og datoen som står øverst på siden: V75 spilles på lørdager, V6 er V65-kupongen med «Jeg spiller V6»-valget.</li>
    <li>I hvert løp: huk av hestenumrene i kolonnene «Mest sannsynlig vinner» og «Andre hester».</li>
    <li>Se at prisen stemmer med det som står over. Ikke øk beløpet.</li>
    <li>Betal før spillestopp. Spillestopp er før første løp starter — klokkeslettet står hos Rikstoto.</li>
  </ol>
  <p><small>Selve spillingen gjør du hos Rikstoto med egen konto og egne penger. Denne siden
  er bare et forslag: vårt eget system er simulert (papir) og spiller aldri for deg.</small></p>
  </section>

  {gevinst_html}

  <section id="resultater">
  <h2>Slik har forslagene gått så langt</h2>
  <p><small>For å se hvordan forslagene gjør det over tid, tester vi dem med oppdiktede penger
  (simulering) i bakgrunnen. Det er bare en test — selve forslaget til deg er det samme.</small></p>
  {paper_html}
  </section>

  <section id="om">
  <h2>Om modellen</h2>
  <details>
    <summary>Historien som startet det</summary>
    <p>I desember 2026 vant en student fra Västra Götaland over én million SEK på
    V75 på Åby med 38 SEK, basert på en statistisk Excel-mal laget med AI-hjelp.
    Men 54,27 systemer traff 7 rette den dagen, og ingen vet om malen slår markedet
    over tid — en enkeltvinst er overlevelsesbias, ikke bevis.</p>
    <p><small>Kilder:
      <a href="https://www.aftonbladet.se/sportbladet/trav365/a/R19we2/storvinster-v75-mannen-vann-en-miljon-med-hjalp-av-ai">Aftonbladet</a>,
      <a href="https://nyheter24.se/nyheter/inrikes/1537628-satsade-38-kronor-pa-v75-vann-en-miljon-med-hjalp-av-ai">Nyheter24</a>,
      <a href="https://travet.dk/ai-i-travsporten-milliongevinst/">Travet.dk</a></small></p>
  </details>
  <details>
    <summary>Modell mot marked (gate 3)</summary>
    {gate_html}
    {modell_rows}
    <p><small>«Marked» er normalisert tote-implied fra sluttodds (proxy — poolprosent
    finnes ikke i Rikstotos åpne API). Modeller uten «marked» i navnet bruker kun
    historikk-features og kan brukes før start uten odds. Lavere log-loss er bedre.</small></p>
  </details>
  <details>
    <summary>Backtest med simulert spill (50 kr per omgang)</summary>
    {back_html}
  </details>
  <details>
    <summary>Metode og regler</summary>
    <ul>
      <li>Vi tester forslagene med oppdiktede penger for å se hvordan de gjør det over tid.
      Systemet plasserer aldri spill for deg og har ingen konto-tilkobling.</li>
      <li>Data: Rikstotos åpne resultater-API (egen innsamling, lav hastighet).
      Features er punkt-i-tid: kun starter før det aktuelle løpet telles.</li>
      <li>Tidsbasert split (aldri random shuffle); prognoser fryses før spillestopp.</li>
      <li>Konklusjon krever minst 8 uker papirhandel.</li>
      <li>Datakilde-beslutning og publiseringsgrenser:
      <a href="datakilde-beslutning.md">datakilde-beslutning.md</a></li>
    </ul>
  </details>
  <details>
    <summary>Ord du kan møte</summary>
    <dl>
      <dt>V75</dt><dd>Syv løp, spilles på lørdager. Treffer du alle syv, kan du vinne mye. Du får også premie for 6 og 5 rette.</dd>
      <dt>V6</dt><dd>Seks løp (V65-kupongen med «Jeg spiller V6»). Du må treffe alle seks, og da betaler V6 det dobbelte av vanlig V65. Fem rette gir ingenting.</dd>
      <dt>Trav</dt><dd>Hesteløp der hesten trekker en liten vogn med en kusk i. Det er dette vi ser på.</dd>
      <dt>Spiker (banker)</dt><dd>Én hest valgt alene i et løp fordi du er mest sikker på den. I tabellen over er det «mest sannsynlig vinner» hvis det bare står én hest i løpet.</dd>
      <dt>Gardering</dt><dd>Å velge flere hester i et løp, for å ha større sjanse til å treffe. Det koster mer per rad.</dd>
      <dt>System</dt><dd>Alle valgene dine samlet. Prisen er antall rader ganget med radprisen (1 kr per rad i V65/V6, 0,60 kr i V75).</dd>
      <dt>Poolprosent</dt><dd>Hvor stor andel av alle pengene publikum har spilt på hver hest. Favoritten har høyest prosent.</dd>
      <dt>Strykninger</dt><dd>Hest som har meldt forfall og ikke starter. Da velger du en annen hest i stedet.</dd>
      <dt>Utbetaling</dt><dd>Det du får hvis du treffer alle løpene. Hvor stor den er avhenger av hvor mange andre som også traff.</dd>
    </dl>
  </details>
  </section>

  <footer>
  {auto_log_html}
  <p>Sist oppdatert {now} (Europe/Oslo) · Kode:
  <a href="https://github.com/kenkri3/hestelop">github.com/kenkri3/hestelop</a> ·
  Forslagene er basert på historikk, men ingen garanti for gevinst. 18+</p>
  </footer>
</main>
<script>{_COPY_JS}</script>
</body>
</html>
"""


def write_side() -> Path:
    out = ROOT / "docs" / "index.html"
    out.write_text(render(), encoding="utf-8")
    return out
