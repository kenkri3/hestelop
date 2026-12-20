# Hesteløp — norsk travmodell med papirhandel

Et forskningsprosjekt som bygger og ærlig validerer en statistisk modell for norsk trav
(Norsk Rikstoto, V65/V75): historiske data → seierssannsynligheter → simulerte
V-systemer → papirhandel med frosne før-start-prognoser. **Ingen ekte penger i v1.**

Inspirasjonen er den svenske studenten som i desember 2026 vant over én million SEK
på V75 med en AI-hjelpen Excel-statistikk-mal for 38 SEK — men en enkeltvinst er
overlevelsesbias, ikke bevis. Dette systemet er bygget for å bevise eller avkrefte
en kant mot poolprosenten (markedets egen prognose) med tidsbasert backtest og
minst åtte uker papirhandel før noen konklusjon trekkes.

- **Live dokumentasjon:** https://kenkri3.github.io/hestelop/
- **Regler:** `config/guardrails.json` (papir låst, simulert maks 50 kr/omgang)
- **Datakilde-beslutning:** `docs/datakilde-beslutning.md` (publiseringskilde i repoet er `docs/`)

## Status (2026-12-11)

- **Modell/backtest ferdig — gate 3 FEILET:** primærmodellen slo ikke markedet
  på holdout (log-loss 1,6429 vs. 1,6218). Konklusjon: ingen bevist kant i v1.
  Se `docs/gates.md` (forhåndsregistrert) og `docs/analyse-blend.md` (utforskende).
- **Papirhandel pågår:** prognoser fryses før start og avregnes etter løpene.
  Første frosne runder: Forus 2026-12-12 og Jarlsberg 2026-12-14 (V65).
  Konklusjon krever minst 8 uker (tidligst ca. 2027-02-05).
- **Vi spiller V6 og V75 (lørdager):** 6-løpsrundene presenteres som V6 — V65 med
  V6-valget, der 6 rette betaler det dobbelte og 5 rette faller bort. Avregningen
  bruker V6-utbetalingen (2 x V65s 6-rett-utbetaling). V75 spilles på lørdager.
  Se `reports/utbetaling.json` (V6-raden er utledet fra V65).
- **Automatisering:** GitHub Actions — `papir.yml` daglig ca. kl. 07:00 avregner
  forfalte runder, fryser nye publiserte norske V-omganger og regenererer
  GitHub Pages; `forny.yml` man/ons/fre fornyer historikk/oppslagstabeller.
  `papir.yml` kjører også `selvsjekk` (modell-picklen i produksjonsmiljøet) og en
  tørrkjøring av hele fryse-kjeden hver dag — begge skriver utenfor papirloggen.
  Alt kun papir/simulering.
- **To armer:** hver omgang fryses med to systemer — `marked` (historikk + marked)
  og `form` (kun historikk). Bare form-armen kan vise om egne features har verdi;
  kriteriet er forhåndsregistrert i `docs/gates.md` (Gate 3b).
- **Kjente begrensninger:** odds-konvensjon er bevist og låst i
  `docs/marked-konvensjon.md`; frysingskilden er en tredjepartsside, se
  `docs/datakilde-risiko.md`.
- Se GitHub Pages for modellkort, backtest og papirhandelslogg.

## Kjøring

```bash
uv venv .venv && VIRTUAL_ENV=$PWD/.venv uv pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m hestelop hent --fra 2026-01-01 --til 2026-12-10
PYTHONPATH=src .venv/bin/python -m hestelop bygg
PYTHONPATH=src .venv/bin/python -m hestelop backtest
PYTHONPATH=src .venv/bin/python -m hestelop papir-auto   # avregn forfalte + frys nye
PYTHONPATH=src .venv/bin/python -m hestelop forny        # ferske løp -> oppslagstabeller
PYTHONPATH=src .venv/bin/python -m hestelop lag-side     # rendrer docs/ til GitHub Pages
```

18+. Papirhandel er simulering, ikke spilltips. Ingen gevinstgaranti.
