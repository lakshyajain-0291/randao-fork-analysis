"""Optimal selfish mixing (Alpturer & Weinberg, AFT 2024).

With ``t`` adversarial tail slots, the adversary can choose any of the ``2**t`` subsets of them to
publish. Each choice gives an independent RANDAO output, i.e. an independent draw of the next
relevant epoch. Missing ``k`` of its own tail slots costs ``k`` slots. The adversary picks the
outcome that maximises

    X - k,   where   X = count' + tail' + v(tail')

and ``v`` is the relative value of entering the next epoch with a tail of a given length.

``solve`` runs relative value iteration on ``v``. The expectation of the maximum over the
``C(t, k)`` outcomes with sacrifice ``k`` is computed exactly from the CDF of ``X``:

    P(max_k (X_k - k) <= x) = prod_k F(x + k) ** C(t, k).

The long-run gain per epoch divided by ``L`` is the adversary's **effective share** of slots,
which is the "SM" column of Table 2 in Nagy et al. (2025).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import comb

import numpy as np

from .model import EPOCH_LENGTH, epoch_distribution


@dataclass(frozen=True)
class Result:
    """Solution of the selfish-mixing problem for one ``alpha``.

    Attributes:
        share: long-run fraction of slots proposed by the adversary (net of missed ones).
        gain: long-run adversarial slots per epoch (``share * L``).
        values: relative value ``v[t]`` of having ``t`` tail slots, normalised so ``v[0] = 0``.
        alpha, L: the parameters.
        iterations: value-iteration steps until convergence.
    """

    share: float
    gain: float
    values: np.ndarray
    alpha: float
    L: int
    iterations: int


def _log_cdf(ps: np.ndarray) -> np.ndarray:
    """Log-CDF lookup table of length ``len(ps) + 1`` indexed by ``searchsorted(..., side="right")``.

    Uses ``log1p(-sf)`` from the upper tail where ``F(x) >= 0.5`` so values arbitrarily close to 1
    neither round to 1.0 nor exceed 1.0 before raising to ``comb(t, k)``.
    """
    cdf = np.cumsum(ps)
    sf = np.cumsum(ps[::-1])[::-1]
    out = np.empty(len(ps) + 1, dtype=float)
    out[0] = -np.inf
    out[-1] = 0.0
    if len(ps) > 1:
        c = cdf[:-1]
        s = sf[1:]
        upper = s <= 0.5
        out[1:-1] = np.where(
            upper,
            np.log1p(-np.where(upper, s, 0.0)),
            np.where(c > 0.0, np.log(np.where(c > 0.0, c, 1.0)), -np.inf),
        )
    return out


def _expected_max(xs: np.ndarray, log_cdf: np.ndarray, t: int) -> float:
    """E[max over k in 0..t, over C(t,k) i.i.d. draws, of (X - k)] for X with sorted support xs."""
    candidates = np.unique(np.concatenate([xs - k for k in range(t + 1)]))
    log_G = np.zeros_like(candidates, dtype=float)
    for k in range(t + 1):
        idx = np.searchsorted(xs, candidates + k, side="right")
        log_G += float(comb(t, k)) * log_cdf[idx]
    G = np.exp(log_G)
    pmf = np.diff(np.concatenate([[0.0], G]))
    return float((candidates * pmf).sum())


@lru_cache(maxsize=512)
def solve(alpha: float, L: int = EPOCH_LENGTH, tol: float = 1e-12, max_iter: int = 5000) -> Result:
    """Optimal selfish-mixing effective share for adversarial stake ``alpha``.

    >>> round(100 * solve(0.2).share, 4)
    20.6777
    """
    if alpha == 0:
        return Result(0.0, 0.0, np.zeros(L + 1), alpha, L, 0)
    dist = epoch_distribution(alpha, L)
    T, C, P = dist.tail, dist.count, dist.prob
    v = np.zeros(L + 1)
    g = 0.0
    iterations = 0
    while True:
        iterations += 1
        if iterations > max_iter:
            raise RuntimeError(f"value iteration did not converge in {max_iter} iterations (alpha={alpha})")
        X = C + T + v[T]
        order = np.argsort(X, kind="stable")
        xs, log_cdf = X[order], _log_cdf(P[order])
        new_v = np.array([_expected_max(xs, log_cdf, t) for t in range(L + 1)])
        g = new_v[0]
        new_v -= g
        converged = np.max(np.abs(new_v - v)) < tol
        v = new_v
        if converged:
            break
    return Result(share=float(g / L), gain=float(g), values=v, alpha=alpha, L=L, iterations=iterations)


def honest_share(alpha: float) -> float:
    """Share with honest behaviour: exactly ``alpha``."""
    return alpha
