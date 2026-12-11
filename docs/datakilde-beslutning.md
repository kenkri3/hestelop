# Datakilde-beslutning (fase 1)

Status: arbeidnotat — endelig beslutning tas når gratis-fallback er prøvd i praksis.

## Evaluert: Travmaskinen-MCP / Travmaskinen API

Kilde: https://travmaskinen.se/api-access og npm-pakken `travmaskinen-mcp` 0.1.0 (MIT-kode).

- Data: nordisk trav (SE/NO/DK/FI), 204 000 løp og 2,06 mill. starter siden 2012,
  kommende V-omganger med startlister, poolfordeling (`pool_pct`) og modell-sannsynlighet
  (`pool_blend_prob`), pluss historikk-endepunkter for hest/kusk/trener/bane.
- Verktøy: `list_upcoming_races`, `get_race_analysis`; REST: `/api/v1/data/games...`
  med `X-API-Key`.
- Pris (SEK/mnd): **Prognoser 1 499** (kommende omganger), **Databas 2499** (hele historikken).
  1 000 kall/mnd, 60/min.
- **Lisensgrense:** «Standardnyckeln gäller för eget bruk. Vill du bygga en tjänst ovanpå
  datan, eller publicera den vidare, kommer vi överens om en kommersiell licens först.»
  → Offentlig GitHub Pages kan ikke viderepublisere data/sannsynligheter fra standardnøkkelen.

## Beslutning (bruker, 2026-12-11): gratis først

Bygg v1 på egen innsamling fra offentlig tilgjengelige kilder. Travmaskinen kjøpes
først senere — og kun dersom modellen viser kant i backtest.

## Gratis kilder prøvd

1. **Gratistravtips.se** (viser ATG-data; oppgir «samtliga rättigheter tillhör ATG»):
   - Kommende og enkelte historiske V65/V75-sider inneholder full startliste
     (form siste 5, kusk/trener, V%-pool), resultat-tabell og utdelinger.
   - **Problem:** de fleste historiske sider serveres strippet (uten tabeller)
     til HTTP-klienter — kun enkelte sider er «FULL». Uegnet som eneste historikkilde,
     men brukbar til papirhandel for kommende runder.
2. **travsport.no baneprogram-PDF-er** (Det Norske Travselskap, offisiell):
   - URL-mønster: `/travbaner/<bane>/DownloadPdf/?location=<KODE>_<ÅÅÅÅMMDD>_Baneprogram.pdf`
   - Inneholder før-start-data: distanse/klasse, hest, kusk/trener, formrader (5 siste).
   - Ingen resultat-PDF via samme mønster (prøvd: Resultat/Resultater/Fasit → tom).
3. **Rikstoto.no**: Angular-SPA; API-endepunkter ennå ikke kartlagt. Prøves i fase 2.

## Publiseringsgrense for GitHub Pages

- Kun egne aggregerte resultater (metrikker, kalibrering, simulert bankroll-kurve)
  og egne modell-outputs publiseres. Ingen rådata fra betalte kilder, ingen nøkler.
- Faktafeil meldes som issues i repoet.

## Åpent

- [ ] Kartlegg Rikstoto-resultat-API eller annen strukturert resultat-kilde for Norge.
- [ ] Avgjør om PDF-formrader alene + resultat fra neste program er robust nok, eller
      om ATG-svenske data skal brukes til trening med norsk validering på vinner-rader.
