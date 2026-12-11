# Markedsfeaturen: hvilken odds-konvensjon gjelder?

Dato: 2026-12-11. Skrevet etter at en gjennomgang mistenkte at treningsfeaturen
`marked_implied = 1/odds` var feil kartlagt mot pool-andel. Etterprøvingen viste
at **featuren er riktig** — mistanken var feil. Dette dokumentet bevarer beviset
så ingen «retter» den til noe verre senere.

## To mulige tolkninger av Rikstotos tote-odds

Rikstoto oppgir odds per hest. De kan bety:

- **H1 — totalavkastning:** du får `d` kroner tilbake per krone spilt.
  Implisitt sannsynlighet ∝ `1/d`.
- **H2 — netto gevinst:** du vinner `d` kroner per krone, og får innsatsen igjen.
  Implisitt sannsynlighet ∝ `1/(1+d)`.

## Bevis fra 2026-datasettet (2 283 løp med odds)

| Sjekk | H1: `1/odds` | H2: `1/(1+odds)` |
|---|---|---|
| Sum per løp, median | **1,267** | 0,989 |
| Sum per løp, 5–95 % | 1,256–1,295 | 0,875–1,067 |
| Andel løp med sum ≥ 1,0 | **100 %** | 43 % |
| Favorittens impliserte sannsynlighet (median) | 0,50 | 0,33 |

En totalisator kan ikke ha en bok som summerer til under 1 — det ville være
garantert tap for arrangøren. H2 gir sum < 1 i 57 % av løpene og er dermed
utelukket. H1 gir en lovlig bok med **rake ≈ 21,3 %** (1,267 = 1/(1−0,213)),
som er et troverdig nivå for norsk V65/V75.

**Konklusjon: oddsen er totalavkastning, og `1/odds` er riktig.**
Normalisering per løp fjerner raken, så `marked_implied` er en gyldig
markeds-andel. Låst i `tests/test_odds_konvensjon.py`.

## Den forskjellen som faktisk finnes: måletidspunkt

Treningen bruker **sluttodds** (etter all omsetning). Papirfrysingen bruker
markedet slik det står på startlisten **før** løpet — altså en tidligere måling
av samme størrelse, pluss avrunding (poolprosent i hele tall, odds med én desimal).

Målt på de to frosne rundene 2026-12-11 (absolutt differanse i implisert
sannsynlighet mellom pool-andel og odds-implisert, normalisert per løp):

| Runde | Median | p90 | n |
|---|---|---|---|
| Forus 12.12 | 0,067 | 0,450 | 64 |
| Jarlsberg 14.14 | 0,101 | 0,252 | 54 |

Det er en reell usikkerhet på 7–10 prosentpoeng for en typisk hest — ikke en
mappingfeil, men **målefeil i tid og presisjon**. Den kan ikke fjernes uten
sluttodds før start, som ikke finnes.

## Hva vi gjør med det

1. `freeze()` lagrer nå **begge** mål per hest: `marked_pool` (publikums andel nå)
   og `marked_odds` (`1/odds` fra startlisten), i tillegg til rå `odds` og `pool_pct`.
   Da blir driften målbar over tid i stedet for antatt.
2. Modellen bruker fortsatt `marked_pool` som feature (minst avledet størrelse).
3. Driften rapporteres som kjent begrensning — den er en del av forklaringen på
   hvorfor papirperioden ikke kan forventes å matche holdout-tallene eksakt.
