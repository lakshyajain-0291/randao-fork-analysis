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


def _expected_max_all(xs: np.ndarray, cdf: np.ndarray, L: int) -> np.ndarray:
    """E[max over k in 0..t, over C(t,k) i.i.d. draws, of (X - k)] for every t in 0..L.

    Vectorised with numpy broadcasting: no Python loop over k or t.

    Write G_t(x) = prod_k F(x + k) ** comb(t, k), the CDF of that maximum. Pascal's
    rule gives G_{t+1}(x) = G_t(x) * G_t(x + 1), so every G_t is built from
    G_0 = F by repeated elementwise multiplies on one shared grid. The grid is the
    set of integer-plus-offset points ``m + frac`` (``frac`` the distinct fractional
    parts of ``xs``): X is an integer plus a relative value, so every jump point
    ``xs - k`` and every point the recurrence reads (``xs + d``, ``|d| <= L``) is
    on it, and in row-major order it is sorted with a ``+1`` shift of one row.
    Expectations come from the tail sum ``E[Y] = c_last - sum_j (c_{j+1} - c_j)
    * G_t(c_j)`` over the sorted grid; the top row sits above max(xs), so G = 1
    there and the clipped shift there is exact.
    """
    fracs = np.unique(xs - np.floor(xs))
    m_lo = int(np.floor(xs.min())) - L
    m_hi = int(np.ceil(xs.max())) + L + 1
    n_frac = len(fracs)
    grid = (np.arange(m_lo, m_hi + 1)[:, None] + fracs[None, :]).ravel()
    n_grid = len(grid)
    idx = np.searchsorted(xs, grid, side="right")
    g = np.where(idx > 0, cdf[np.maximum(idx - 1, 0)], 0.0)  # G_0 = F on the grid
    shift = np.minimum(np.arange(n_grid) + n_frac, n_grid - 1)
    cols = np.empty((n_grid, L + 1))
    cols[:, 0] = g
    for t in range(L):
        g = g * g[shift]
        cols[:, t + 1] = g
    dc = np.diff(grid)
    return grid[-1] - (dc[:, None] * cols[:-1]).sum(axis=0)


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
        xs, cdf = X[order], np.cumsum(P[order])
        new_v = _expected_max_all(xs, cdf, L)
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
