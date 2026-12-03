"""Logit market from Calvano et al. (2020) and Fish, Gonczarowski, Shorrer (2024).

Two LP pools compete on fee. Trader flow splits across the pools and an
outside option (trading elsewhere) by a logit rule:

    q_i = beta * exp((a_i - p_i/alpha)/mu) / (sum_j exp((a_j - p_j/alpha)/mu) + exp(a_0/mu))

p_i is the pool's fee in price units, alpha is a currency scale, c is the LP's
unit cost (in the same units as p, so cost = c * alpha). Profit = (p_i - c*alpha) * q_i.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq, minimize_scalar


@dataclass(frozen=True)
class Market:
    a: float = 2.0
    a0: float = 0.0
    mu: float = 0.25
    beta: float = 100.0
    c: float = 1.0
    alpha: float = 1.0
    n: int = 2

    @property
    def cost(self) -> float:
        return self.c * self.alpha

    def quantities(self, prices) -> np.ndarray:
        p = np.asarray(prices, dtype=float) / self.alpha
        e = np.exp((self.a - p) / self.mu)
        return self.beta * e / (e.sum() + math.exp(self.a0 / self.mu))

    def profits(self, prices) -> np.ndarray:
        p = np.asarray(prices, dtype=float)
        return (p - self.cost) * self.quantities(p)

    def outside_share(self, prices) -> float:
        return 1.0 - self.quantities(prices).sum() / self.beta

    def best_response(self, rival_prices) -> float:
        """Myopic best response of one pool to fixed rival prices."""
        rivals = list(rival_prices)

        def neg(pi):
            return -self.profits([pi] + rivals)[0]

        lo, hi = self.cost, self.cost + 5 * self.alpha
        return float(minimize_scalar(neg, bounds=(lo, hi), method="bounded",
                                     options={"xatol": 1e-10}).x)

    def nash(self) -> float:
        """Symmetric Bertrand-Nash price (fixed point of best response)."""
        p = self.cost * 1.5
        for _ in range(500):
            p_new = self.best_response([p] * (self.n - 1))
            if abs(p_new - p) < 1e-12:
                break
            p = p_new
        return p

    def monopoly(self) -> float:
        """Symmetric joint-profit-maximising price (cartel)."""
        def neg(p):
            return -self.profits([p] * self.n).sum()
        return float(minimize_scalar(neg, bounds=(self.cost, self.cost + 5 * self.alpha),
                                     method="bounded", options={"xatol": 1e-10}).x)

    def benchmarks(self) -> dict:
        pn, pm = self.nash(), self.monopoly()
        return {
            "p_nash": pn, "p_monopoly": pm,
            "pi_nash": float(self.profits([pn] * self.n)[0]),
            "pi_monopoly": float(self.profits([pm] * self.n)[0]),
        }

    def delta(self, profit: float) -> float:
        """Collusion index: 0 = competitive (Nash) profit, 1 = cartel profit."""
        b = self.benchmarks()
        return (profit - b["pi_nash"]) / (b["pi_monopoly"] - b["pi_nash"])


if __name__ == "__main__":
    for alpha in (1.0, 3.2, 10.0):
        m = Market(alpha=alpha)
        b = m.benchmarks()
        print(f"alpha={alpha}: p_nash/alpha={b['p_nash']/alpha:.4f} "
              f"p_mono/alpha={b['p_monopoly']/alpha:.4f} "
              f"pi_nash={b['pi_nash']:.4f} pi_mono={b['pi_monopoly']:.4f}")
