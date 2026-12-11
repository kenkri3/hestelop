"""Simulert systembygger og backtest (kun papir — ingen spillplassering).

Systembygger: gredig utvidelse av heste-mengden per avdeling innenfor radbudsjett.
Geinsten ved å legge til neste hest i en avdeling måles som økning i
P(alle avdelinger treffes) per ekstra systemrad.

Utbetaling i backtest: kun fulltreff (alle ben med) × utbetaling_full_per_rad
fra Rikstoto (vGameProgress på siste ben). Delutdelinger (f.eks. 5 av 6) utelates
— ROI er dermed konservativ og dokumentert slik.
"""
from __future__ import annotations

import math

RADPRIS_KR = {"V65": 1.0, "V75": 0.60}  # Rikstoto priceinfo, øre/100
BUDSJETT_KR = 50.0


def build_system(legs: list[list[tuple[int, float]]], budget_rows: int):
    """legs: per avdeling liste av (startnummer, sannsynlighet normalisert).

    Returnerer (valgte per avdeling, antall_rader, modellens P(fulltreff)).
    """
    selected: list[list[tuple[int, float]]] = []
    for leg in legs:
        ordered = sorted(leg, key=lambda x: -x[1])
        selected.append([ordered[0]] if ordered else [])

    def rows(sel) -> int:
        r = 1
        for s in sel:
            r *= max(1, len(s))
        return r

    def p_all(sel) -> float:
        p = 1.0
        for s in sel:
            p *= sum(x[1] for x in s)
        return p

    cur_rows = rows(selected)
    cur_p = p_all(selected)
    while True:
        best = None
        for li, leg in enumerate(legs):
            ordered = sorted(leg, key=lambda x: -x[1])
            chosen = {x[0] for x in selected[li]}
            nxt = next((x for x in ordered if x[0] not in chosen), None)
            if nxt is None:
                continue
            trial = [list(s) for s in selected]
            trial[li] = trial[li] + [nxt]
            new_rows = rows(trial)
            if new_rows > budget_rows:
                continue
            gain = p_all(trial) - cur_p
            added = new_rows - cur_rows
            score = gain / added if added > 0 else gain
            if best is None or score > best[0]:
                best = (score, li, nxt, new_rows, p_all(trial))
        if best is None:
            break
        _, li, nxt, cur_rows, cur_p = best
        selected[li] = selected[li] + [nxt]
    return [[n for n, _ in s] for s in selected], cur_rows, cur_p


def simulate(test, rounds, prob_col_model: str, prob_col_control: str) -> dict:
    """Simuler per omgang i test-delen. rounds: DataFrame fra features.flatten."""
    out = {"modell": _run(test, rounds, prob_col_model),
           "kontroll_marked": _run(test, rounds, prob_col_control)}
    return out


def _run(test, rounds, prob_col: str) -> dict:
    by_race = {
        rk: list(zip(g["startnummer"], g[prob_col], g["vant"]))
        for rk, g in test.groupby("race_key")
    }
    totals = {"omganger": 0, "innsats": 0.0, "utbetaling": 0.0, "fulltreff": 0}
    equity = 0.0
    max_dd = 0.0
    peak = 0.0
    curve = []
    for _, rnd in rounds.iterrows():
        prod = rnd["produkt"]
        legs_n = rnd["legs"]
        raceday = rnd["raceday"]
        legs = []
        winners = []
        ok = True
        for leg_no in legs_n:
            rk = f"{raceday}#{leg_no}"
            starters = by_race.get(rk)
            if not starters:
                ok = False
                break
            legs.append([(int(n), float(p)) for n, p, _ in starters])
            w = [int(n) for n, _, v in starters if v == 1]
            winners.append(w[0] if w else None)
        if not ok or any(w is None for w in winners):
            continue
        price = RADPRIS_KR.get(prod, 1.0)
        budget_rows = int(BUDSJETT_KR // price)
        selected, n_rows, p_all = build_system(legs, budget_rows)
        stake = n_rows * price
        hit = all(winners[i] in selected[i] for i in range(len(winners)))
        div = rnd.get("utbetaling_full_per_rad")
        payout = float(div) if (hit and div) else 0.0
        totals["omganger"] += 1
        totals["innsats"] += stake
        totals["utbetaling"] += payout
        totals["fulltreff"] += 1 if hit else 0
        equity += payout - stake
        peak = max(peak, equity)
        max_dd = min(max_dd, equity - peak)
        curve.append(
            {"runde": rnd["runde_id"], "innsats": stake, "utbetaling": payout,
             "kumulativt": round(equity, 2), "p_fulltreff_modell": round(p_all, 6)}
        )
    roi = (totals["utbetaling"] / totals["innsats"] - 1.0) if totals["innsats"] else None
    return {
        **totals,
        "roi": roi,
        "maks_drawdown_simulert": round(max_dd, 2),
        "kurve": curve,
    }
