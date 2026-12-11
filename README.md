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

## Status

Under bygging. Se GitHub Pages for modellkort, backtest og papirhandelslogg.

## Kjøring (kommer)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m hestelop hent
python -m hestelop backtest
python -m hestelop lag-side   # rendrer docs/ til GitHub Pages
```

18+. Papirhandel er simulering, ikke spilltips. Ingen gevinstgaranti.
