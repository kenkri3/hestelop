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
