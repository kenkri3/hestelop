# Forhåndsregistrerte gates — skrevet før første modellkjøring (2026-12-11)

Ingen modell er trent når dette skrives. Kriteriene kan ikke flyttes i etterkant
uten at det dokumenteres som avvik.

## Gate 2 — dataset
- Minst én hel sesong? Nei: v1 samler 2026-01-01 → 2026-12-10 (norske trav-V65/V75-dager).
- Lekkasje-test grønn: features for en start endres ikke av utfallet av samme/fremtidige løp.

## Gate 3 — modell vs. marked (primær)
- Primærmodell: `gb_form_marked` (gradient boosting, historikk-features + marked-implied).
- Holdout: siste 25 % av datoene (tidsbasert split, cutoff printes i metrics.json).
- **Passert hvis log-loss(primærmodell) < log-loss(marked)** på holdout, der marked =
  normalisert tote-implied fra sluttodds (proxy for poolprosent).
- Sekundært (rapporteres, styrer ikke gate): form-modell uten marked, logistikk-varianter,
  Brier og topp1-andel. Kalibrering inspiseres visuelt fra metrikkene som finnes.

## Gate 4 — simulerte spill (sekundær, ingen betingelse for papir)
- Samme systembygger og 50 kr-budsjett for modell og kontroll (markedssannsynligheter).
- Rapporteres: omganger, fulltreff, simulert innsats/utbetaling (kun fulltreff), ROI, drawdown.
- Ingen ROI-påstand trekkes fra perioden alene; utvalget er for lite til å bevise spillverdi.

## Papirhandel (fase 5)
- Prognoser fryses før start med tidsstempel; minst 8 uker før konklusjon.
- Ingen ekte penger. Avregning med Rikstoto-utbetaling for fulltreff.

## Ærlighetsregel
Feiler gate 3, er konklusjonen «ingen bevist kant i v1» — og siden viser nettopp det.

---

## Gate 3b (v2) — forhåndsregistrert 2026-12-11, FØR første to-armede frysing

Bakgrunn: gate 3 feilet, og modellens toppvalg er den samme hesten som
publikums favoritt i 10 av 12 frosne løp. Marked-armen kan derfor ikke svare på
om *våre* features tilfører noe. Derfor fryses to armer per omgang:

- **arm `marked`**: `gb_form_marked` (historikk + marked) — samme som før.
- **arm `form`**: `gb_form` (kun historikk-features, ingen odds/pool) — den
  eneste armen som kan vise om egne features har verdi.

**Kriterium (skal ikke flyttes etterpå):** når minst 8 uker med frosne,
avregnede runder foreligger, sammenlignes armene mot en marked-baseline
(kun favorittene, samme budsjett) på:

1. fulltreff-frekvens, og
2. simulert resultat i kroner (kun fulltreff-utbetaling, som i backtesten).

`form`-armen erklæres kun å ha verdi hvis den slår marked-baselinen på begge.
Er forskjellen innenfor støy, konklusjonen blir «ingen bevist kant» — også for v2.

**Budsjett:** 50 kr per arm per omgang. Armene skal aldri summeres til ett spill,
verken i loggen eller på siden.

## Kjente begrensninger som ikke er gates

- Markedsfeaturen i trening bruker sluttodds, mens frysingen bruker markedet
  før løpet (median avvik 7–10 prosentpoeng, se `marked-konvensjon.md`).
- Hest/kusk-historikk i skyen kommer fra oppslagstabeller som fornyes man/ons/fre.
- Frysingskilden er en tredjepartsside (Gratistravtips); fallback er ikke bygget.
