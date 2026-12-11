# Utforskende blend-analyse — etter gate 3 (er IKKE en gate-passering)

Dato: 2026-12-11. Denne analysen er utført *etter* at gate 3 feilet og endrer
ingenting ved den forhåndsregistrerte konklusjonen («ingen bevist kant i v1»).
Formålet er kun å forstå om modellen bærer signal utover markedet.

## Metode

- Kun treningsæraen brukes: trening før 2026-06-01 (8 728 startere),
  validering 2026-06-01 → 2026-09-21 (754 løp). Holdout fra gate 3
  (22.09.2026 →) er ikke brukt her.
- Aritmetisk blend: `p = α·marked + (1−α)·modell` for α i {0, …, 1}.

## Resultater (log-loss, lavere er bedre)

| α (marked-andel) | gb_form_marked blend | gb_form blend |
|---|---|---|
| 0,00 (ren modell) | 1,9418 | 2,3273 |
| 0,25 | 1,7257 | 1,9495 |
| 0,50 | 1,6517 | 1,7798 |
| 0,65 | 1,6285 | 1,7107 |
| 0,75 | 1,6192 | 1,6741 |
| 0,85 | 1,6145 | 1,6446 |
| 0,90 | 1,6137 | 1,6326 |
| 1,00 (rent marked) | 1,6153 | 1,6153 |

Beste blend (α=0,90, gb_form_marked) vs. rent marked:
differanse +0,00162 i log-loss til blendens fordel, SE 0,00240, **t = 0,68** —
altså fullt forenlig med null effekt. Form-modellen uten marked slår aldri
markedet, selv med 90 % marked i blenden.

## Tolkning

Det finnes ikke målbart signal utover markedet i nåværende features/modeller.
Optimal «modell» er tilnærmet rent marked — noe som også forklarer hvorfor
backtest-kontrollen (marked) slo modellen.

## Hva som ikke gjøres nå

- Papirmodellen byttes ikke midt i perioden basert på denne analysen
  (det ville vært tuning, og frosne prognoser skal være konsistente).
- Ingen ny gate registreres mot samme historikk. En framtidig v2 må
  forhåndsregistreres og evalueres på nye, urørte data (f.eks. papirperioden
  eller senere sesonger) med nye features (ekte poolprosent-snapshots,
  banespesifikke spor-effekter, utstyr/endringer).
