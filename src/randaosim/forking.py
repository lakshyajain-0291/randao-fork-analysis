"""The EAS(2, 1) model of Nagy et al. (2025), Section 4.2: selfish mixing plus forking.

``solve(alpha)`` is the paper's 16-state model. ``solve(alpha, m=...)`` keeps the same single forking
pattern (``AH·A``) but lets selfish mixing use up to ``m`` tail slots (``A^t·``, ``t <= m``); ``m = 2``
is EAS(2, 1), and ``m = 32`` with forking switched off is exactly the selfish-mixing model of
Alpturer & Weinberg. This gives a simple convergence study in ``m``.

A state is an *extended attack string* ``as * as_t`` (16 states):

- ``as`` in ``{H·, A·, AA·, AH·A}``: the slots around the current epoch boundary (e / e+1), which
  decide how the adversary can influence ``R_e`` and therefore the proposers of epoch e+2;
- ``as_t`` in ``{H, A, AA, AH}``: the last two slots of epoch e+1, already known because epoch
  e+1's proposers were fixed two epochs earlier.

Every RANDAO outcome the adversary can choose between gives an independent epoch e+2 string.
That string gives the immediate reward (adversarial slots in e+2) and, together with ``as_t``,
the next state. With ``X = count(e+2) + U(next state)``:

- ``H·``: no choice, value ``E[X]``.
- ``A·``: propose or miss slot 31: ``E[max(X1, X2 - 1)]``.
- ``AA·``: four outcomes with sacrifices 0, 1, 1, 2.
- ``AH·A``: at slot 30 the adversary already knows the outcome of a fork (its own slot 30 is in,
  the honest slot 31 is reorged out), ``x_fork``, but not the honest reveal of slot 31. It either
  proposes honestly (value ``E[X]``: the *no-forking threshold*, Definition 6) or hides its block;
  after slot 31 it then picks the better of finishing the fork (``x_fork``) and *regretting*
  (giving up slot 30: ``X' - 1``). So ``U = E[max(E[X], E[max(x_fork, X' - 1)])]`` (Theorem 3).

Values are found by relative value iteration (Equation 6). The long-run gain per epoch divided by
32 is the adversary's effective share of slots.

This is the paper's illustrative model with 16 states. The paper's headline column of Table 2
uses the much larger EAS(6, 2), so the numbers here sit between selfish mixing and that column.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import comb

import numpy as np

from .attack_strings import P_BOOST, forking_feasible

L = 32


def tail_labels(m: int) -> tuple[str, ...]:
    """Possible endings of an epoch: ``H`` (..HH), ``AH`` (..AH), and ``A``*t for t = 1..m (capped)."""
    return ("H", "AH") + tuple("A" * t for t in range(1, m + 1))


def attack_strings(m: int) -> tuple[str, ...]:
    return ("H·", "AH·A") + tuple("A" * t + "·" for t in range(1, m + 1))


def states(m: int = 2) -> tuple[str, ...]:
    """All extended attack strings ``as*as_t`` of the model with tail cap ``m`` (16 for m = 2)."""
    return tuple(f"{a}*{t}" for a in attack_strings(m) for t in tail_labels(m))


STATES = states(2)


def attack_string(tail: str, head: str, can_fork: bool) -> str:
    """Attack string formed by an epoch's tail label and the next epoch's first slot."""
    if tail.startswith("A") and tail != "AH":
        return tail + "·"
    if tail == "AH" and head == "A" and can_fork:
        return "AH·A"
    return "H·"


@dataclass(frozen=True)
class Outcome:
    """Distribution of one epoch string: adversarial count, slot-0 owner, tail label, probability."""

    count: np.ndarray
    head: np.ndarray
    tail: np.ndarray
    prob: np.ndarray


@dataclass(frozen=True)
class ForkingResult:
    share: float
    gain: float
    values: dict[str, float]  # relative utility, normalised so U(H·*H) = 0
    p_hide: dict[str, float]  # for AH·A states: probability of starting a fork at slot 30
    alpha: float
    p_boost: float
    m: int
    iterations: int


@lru_cache(maxsize=256)
def epoch_outcomes(alpha: float, m: int) -> Outcome:
    """Exact joint distribution of (count, head, tail label) for one i.i.d. epoch string."""
    counts, heads, tails, probs = [], [], [], []
    b = alpha
    q = 1 - alpha

    def add(head: str, label: str, fixed_a: int, free: int, p: float) -> None:
        for c in range(free + 1):
            counts.append(c + fixed_a + (head == "A"))
            heads.append(head)
            tails.append(label)
            probs.append(p * comb(free, c) * b**c * q ** (free - c))

    for head in "AH":
        ph = b if head == "A" else q
        # slot 31 honest: slot 30 decides between "AH" and "H"; slots 1..29 are free
        add(head, "AH", 1, 29, ph * q * b)
        add(head, "H", 0, 29, ph * q * q)
        # slot 31 adversarial: a run of exactly t adversarial slots among slots 1..31
        for t in range(1, 31):
            add(head, "A" * min(t, m), t, 30 - t, ph * b**t * q)
        add(head, "A" * min(31, m), 31, 0, ph * b**31)
    return Outcome(np.array(counts), np.array(heads), np.array(tails), np.array(probs))


def _expected_max_with_sacrifices(xs: np.ndarray, cdf: np.ndarray, multiplicity: dict[int, int]) -> float:
    """E[max over outcomes of (X - k)], with ``multiplicity[k]`` i.i.d. outcomes of sacrifice k.

    Vectorised over the sacrifice values: one candidate grid, one ``searchsorted``
    for the whole shifted grid, and a weighted log-sum for the product
    ``prod_k F(x + k) ** multiplicity[k]``.
    """
    ks = np.array(sorted(multiplicity))
    ns = np.array([multiplicity[int(k)] for k in ks], dtype=float)
    cand = np.unique(np.concatenate([xs - k for k in ks]))
    grid = cand[:, None] + ks
    idx = np.searchsorted(xs, grid, side="right")
    F = np.where(idx > 0, cdf[np.maximum(idx - 1, 0)], 0.0)
    logF = np.where(F > 0, np.log(np.where(F > 0, F, 1.0)), 0.0)
    logG = logF @ ns
    logG = np.where((F == 0) @ ns > 0, -np.inf, logG)
    G = np.exp(logG)
    pmf = np.diff(np.concatenate([[0.0], G]))
    return float((cand * pmf).sum())


class _Model:
    def __init__(self, alpha: float, p_boost: float, m: int, allow_fork: bool):
        self.m = m
        self.states = states(m)
        self.can_fork = allow_fork and forking_feasible(1, 1, alpha, p_boost)
        self.out = epoch_outcomes(alpha, m)
        self.index = index = {s: i for i, s in enumerate(self.states)}
        self.next_idx = {
            t: np.array(
                [
                    index[f"{attack_string(t, h, self.can_fork)}*{nt}"]
                    for h, nt in zip(self.out.head, self.out.tail, strict=True)
                ]
            )
            for t in tail_labels(m)
        }

    def values(self, U: np.ndarray) -> tuple[np.ndarray, dict[str, float]]:
        """One Bellman update for every state; also returns P(hide at slot 30) for AH·A states."""
        new_U = np.empty(len(self.states))
        p_hide: dict[str, float] = {}
        for cur_tail in tail_labels(self.m):
            X = self.out.count + U[self.next_idx[cur_tail]]
            order = np.argsort(X, kind="stable")
            xs, ps = X[order], self.out.prob[order]
            cdf = np.cumsum(ps)
            mean = float((xs * ps).sum())
            for as_ in attack_strings(self.m):
                i = self.index[f"{as_}*{cur_tail}"]
                if as_ == "H·" or (as_ == "AH·A" and not self.can_fork):
                    new_U[i] = mean  # AH·A is unreachable when forking is infeasible
                    if as_ == "AH·A":
                        p_hide[f"{as_}*{cur_tail}"] = 0.0
                elif as_ == "AH·A":
                    # x_fork is known at slot 30; X' (after the honest reveal of slot 31) is not.
                    inner = np.maximum(xs[:, None], xs[None, :] - 1) @ ps
                    hide = inner > mean
                    new_U[i] = float((np.where(hide, inner, mean) * ps).sum())
                    p_hide[f"{as_}*{cur_tail}"] = float(ps[hide].sum())
                else:
                    t = len(as_) - 1  # "A"*t + "·"
                    mult = {k: comb(t, k) for k in range(t + 1)}
                    new_U[i] = _expected_max_with_sacrifices(xs, cdf, mult)
        return new_U, p_hide


@lru_cache(maxsize=512)
def solve(
    alpha: float,
    p_boost: float = P_BOOST,
    m: int = 2,
    allow_fork: bool = True,
    tol: float = 1e-11,
    max_iter: int = 10_000,
) -> ForkingResult:
    """Optimal policy of the model with tail cap ``m`` (``m = 2``: the paper's EAS(2, 1))."""
    if not 0 < alpha < 0.5:
        raise ValueError(f"alpha must be in (0, 0.5), got {alpha}")
    if not 1 <= m <= 31:
        raise ValueError(f"m must be in [1, 31], got {m}")
    model = _Model(alpha, p_boost, m, allow_fork)
    S = model.states
    U = np.zeros(len(S))
    ref = S.index("H·*H")
    iterations = 0
    while True:
        iterations += 1
        if iterations > max_iter:
            raise RuntimeError(f"value iteration did not converge (alpha={alpha}, m={m})")
        new_U, _ = model.values(U)
        g = new_U[ref]
        new_U -= g
        done = np.max(np.abs(new_U - U)) < tol
        U = new_U
        if done:
            break
    _, p_hide = model.values(U)
    return ForkingResult(
        share=float(g / L),
        gain=float(g),
        values=dict(zip(S, U.tolist(), strict=True)),
        p_hide=p_hide,
        alpha=alpha,
        p_boost=p_boost,
        m=m,
        iterations=iterations,
    )
