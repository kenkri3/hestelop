# Risiko: frysingskilden er en tredjepartsside

Dato: 2026-12-11. Beslutningsnotat fra en tidsbegrenset gjennomgang av om
Rikstotos egne åpne endepunkter kan erstatte Gratistravtips som kilde for
**kommende** startlister.

## Det som ble prøvd

| Endepunkt | Resultat |
|---|---|
| `GET /api/results/racedays/{fra}/{til}/list` (fremtidig intervall) | Returnerer **bare dager med ferdige resultater**. For 12.–20. desember kom kun 11. desember tilbake, med `progressStatus: Finished`. |
| `GET /api/racedays/{dato}/raceInfo` | 404 — nøkkelen må være en raceday-ID (`XX_NR_YYYY-MM-DD`), ikke en dato. |
| `GET /api/racedays/{dato}/races` | Tomt svar. |
| `GET /api/bettinginfo/priceinfo` | Virker, men gir bare radpriser (brukes allerede). |

Konklusjon: **Rikstotos åpne API gir ikke kommende startlister** uten
innlogging. Historikk (resultater) er åpent; forkunnskap er det ikke.

## Konsekvens

Forslagene på siden avhenger av at Gratistravtips publiserer utvidet startliste
for norske V65/V75-omganger, typisk 1–4 dager før. Det er en reell driftsrisiko:

- Endrer de markup, feiler `parse_startlist` og `papir-auto` logger
  «hoppet over» i stedet for å fryse.
- Stenger de ute klienter, stopper hele papirperioden til en ny kilde er bygget.
- Vi har ingen avtale som gir rett til å hente sidene.

Automatikken er herdet mot *forbigående* feil (retries, `continue-on-error`,
driftslogg), men ikke mot at kilden forsvinner permanent.

## Mulige erstatninger, i prioritert rekkefølge

1. **Travsport.no baneprogram (PDF).** Offentlig, norsk, inneholder startlister.
   Ikke bygget — tidligere gjennomgang fant ingen stabil PDF-mal for resultater,
   men program-PDF-er er en annen sak og bør undersøkes først.
2. **Autentisert Rikstoto-økt.** Krever innlogging og vilkårsavklaring; ikke aktuelt
   uten eksplisitt beslutning.
3. **Travmaskinen (betalt).** 1 499–2 499 SEK/mnd, med pool-prosent og modell-
   sannsynlighet i tillegg. Ble vurdert og utsatt i fase 1 (`datakilde-beslutning.md`).

## Beslutning nå

Vi bytter **ikke** kilde. Gratistravtips blir stående med risikoen dokumentert,
fordi alternativene er enten uferdige (1) eller krever penger/vilkår (2, 3).
Skulle kilden falle bort, er peg-en: bygg (1) først, og la papirperioden stå
stille til den virker — heller enn å fylle loggen med en svakere kilde uten
sammenlignbart grunnlag.
