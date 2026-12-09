"""Figures for the post and the notebook. Every function returns a matplotlib Figure."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from . import attack_strings, bitcoin, forking, montecarlo, selfish_mixing  # noqa: E402

# Table 2 of Nagy et al. (2025), SM + forking column (their EAS(6, 2) model), in percent.
PAPER_SM_FORK = {
    0.01: 1.0011,
    0.05: 5.0483,
    0.10: 10.1882,
    0.15: 15.4243,
    0.20: 20.9583,
    0.25: 26.6090,
    0.30: 32.8356,
    0.35: 40.2870,
    0.40: 47.4946,
    0.45: 53.7777,
}

COLORS = {
    "honest": "#7f7f7f",
    "sm": "#1f77b4",
    "fork": "#d62728",
    "paper": "#000000",
    "btc": "#ff7f0e",
}


def _style(ax, xlabel="adversary stake α", ylabel=None):
    ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
    ax.grid(alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)


def effective_share(alphas=None):
    """Effective share of slots vs stake: honest, selfish mixing, EAS(2,1), the paper's column, Bitcoin."""
    alphas = np.round(np.arange(0.05, 0.451, 0.025), 3) if alphas is None else np.asarray(alphas)
    sm = [100 * selfish_mixing.solve(a).share for a in alphas]
    fk = [100 * forking.solve(a).share for a in alphas]
    btc = [100 * bitcoin.selfish_mining_revenue(a, 1.0) for a in alphas]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(100 * alphas, 100 * alphas, "--", color=COLORS["honest"], label="honest (share = stake)")
    ax.plot(100 * alphas, sm, color=COLORS["sm"], label="selfish mixing (Alpturer & Weinberg)")
    ax.plot(100 * alphas, fk, color=COLORS["fork"], label="selfish mixing + forking, EAS(2,1) (ours)")
    pa = sorted(PAPER_SM_FORK)
    ax.plot(
        [100 * a for a in pa],
        [PAPER_SM_FORK[a] for a in pa],
        "o",
        color=COLORS["paper"],
        ms=4,
        label="SM + forking, EAS(6,2) (paper, Table 2)",
    )
    ax.plot(100 * alphas, btc, ":", color=COLORS["btc"], label="Bitcoin selfish mining, γ = 1")
    _style(ax, "adversary stake α (%)", "share of slots / blocks (%)")
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def gain_over_honest(alphas=None):
    """Extra share (percentage points) over the honest share: makes the small differences visible."""
    alphas = np.round(np.arange(0.05, 0.451, 0.025), 3) if alphas is None else np.asarray(alphas)
    sm = [100 * (selfish_mixing.solve(a).share - a) for a in alphas]
    fk = [100 * (forking.solve(a).share - a) for a in alphas]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(100 * alphas, sm, color=COLORS["sm"], label="selfish mixing")
    ax.plot(100 * alphas, fk, color=COLORS["fork"], label="SM + forking, EAS(2,1) (ours)")
    pa = sorted(PAPER_SM_FORK)
    ax.plot(
        [100 * a for a in pa],
        [PAPER_SM_FORK[a] - 100 * a for a in pa],
        "o",
        color=COLORS["paper"],
        ms=4,
        label="SM + forking, EAS(6,2) (paper)",
    )
    ax.axvline(20, color=COLORS["honest"], lw=0.8, ls="--")
    ax.text(20.3, ax.get_ylim()[1] * 0.9, "forking possible (α ≥ 20%)", fontsize=8, color="#555")
    _style(ax, "adversary stake α (%)", "extra share over honest (percentage points)")
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def utilities(alphas=None):
    """Figure 6 analogue: the utility of each of the 16 EAS(2,1) states vs α."""
    alphas = np.linspace(0.2, 0.45, 11) if alphas is None else np.asarray(alphas)
    sols = [forking.solve(a) for a in alphas]
    fig, axes = plt.subplots(1, 4, figsize=(12, 3.2), sharey=True)
    names = {"H": "HH", "A": "HA", "AA": "AA", "AH": "AH"}
    colors = {"AA": "#d62728", "A": "#2ca02c", "AH": "#9467bd", "H": "#1f77b4"}
    for ax, prefix in zip(axes, ("H·", "A·", "AH·A", "AA·"), strict=True):
        for tail in ("AA", "A", "AH", "H"):
            ax.plot(
                alphas, [s.values[f"{prefix}*{tail}"] for s in sols], color=colors[tail], label=names[tail]
            )
        ax.set_title(f"prefix {prefix}", fontsize=10)
        _style(ax)
    axes[0].set_ylabel("utility (relative to H·*HH)")
    axes[-1].legend(title="tail of e+1", fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def convergence(alphas=(0.2, 0.3, 0.4, 0.45), ms=(2, 3, 4, 5, 6, 8)):
    """Share as the selfish-mixing tail cap m grows (same AH·A fork), against SM and the paper."""
    fig, ax = plt.subplots(figsize=(7, 4.5))
    cmap = plt.get_cmap("viridis")
    for i, a in enumerate(alphas):
        c = cmap(i / max(1, len(alphas) - 1))
        ys = [100 * forking.solve(a, m=m).share - 100 * a for m in ms]
        ax.plot(ms, ys, "o-", color=c, label=f"α = {a:.2f}")
        ax.axhline(100 * selfish_mixing.solve(a).share - 100 * a, color=c, ls=":", lw=1)
        if a in PAPER_SM_FORK:
            ax.axhline(PAPER_SM_FORK[a] - 100 * a, color=c, ls="--", lw=1)
    _style(ax, "tail cap m (m = 2 is EAS(2,1))", "extra share over honest (pp)")
    ax.set_title("solid: ours · dotted: selfish mixing · dashed: paper's EAS(6,2)", fontsize=9)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def action_mix(alphas=None, n_epochs=20_000, seed=0):
    """Fig 8 analogue for EAS(2,1): how often each action is taken, from Monte Carlo."""
    alphas = np.round(np.arange(0.05, 0.451, 0.05), 3) if alphas is None else np.asarray(alphas)
    rows = [montecarlo.simulate_forking(a, n_epochs=n_epochs, seed=seed) for a in alphas]
    data = np.array([[r.honest, r.selfish_mixing, r.fork, r.regret] for r in rows]).T * 100
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.stackplot(
        100 * alphas,
        data,
        labels=["honest", "selfish mixing", "fork", "regret"],
        colors=["#c7c7c7", COLORS["sm"], COLORS["fork"], "#ff9896"],
    )
    _style(ax, "adversary stake α (%)", "share of epochs (%)")
    ax.set_ylim(0, 100)
    ax.legend(loc="lower left", fontsize=8, frameon=True)
    fig.tight_layout()
    return fig, rows


def proposer_boost(p_boosts=(0.2, 0.3, 0.4, 0.5), alpha=0.3):
    """Left: minimum stake for the AH·A fork (Theorem 1). Right: EAS(2,1) gain over SM at one α."""
    pb = np.linspace(0.0, 0.6, 61)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8))
    a1.plot(pb, [100 * attack_strings.min_alpha_for_fork(1, 1, p) for p in pb], color=COLORS["fork"])
    a1.axvline(0.4, color=COLORS["honest"], ls="--", lw=0.8)
    a1.text(0.41, 30, "today: 0.4", fontsize=8)
    _style(a1, "proposer boost", "min stake to fork AH·A (%)")
    sm = selfish_mixing.solve(alpha).gain
    gains = [forking.solve(alpha, p_boost=p).gain - sm for p in p_boosts]
    a2.bar([str(p) for p in p_boosts], gains, color=COLORS["fork"])
    _style(a2, "proposer boost", f"extra slots/epoch over SM at α = {alpha}")
    fig.tight_layout()
    return fig


def epoch_length(Ls=(8, 16, 32, 64), alphas=None):
    """Selfish-mixing extra share for different epoch lengths (cf. Alpturer & Weinberg, Fig 4)."""
    alphas = np.round(np.arange(0.05, 0.451, 0.05), 3) if alphas is None else np.asarray(alphas)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for L in Ls:
        ax.plot(
            100 * alphas,
            [100 * (selfish_mixing.solve(a, L=L).share - a) for a in alphas],
            "o-",
            label=f"L = {L}",
        )
    _style(ax, "adversary stake α (%)", "selfish-mixing extra share (pp)")
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def bitcoin_gamma(gammas=(0.0, 0.5, 1.0)):
    """Bitcoin selfish mining revenue for several γ, next to RANDAO selfish mixing."""
    alphas = np.linspace(0.01, 0.45, 45)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(100 * alphas, 100 * alphas, "--", color=COLORS["honest"], label="honest")
    for g, ls in zip(gammas, ("-", "-.", ":"), strict=True):
        rev = [100 * max(a, bitcoin.selfish_mining_revenue(a, g)) for a in alphas]
        ax.plot(
            100 * alphas, rev, ls, color=COLORS["btc"], label=f"Bitcoin SM1, γ = {g} (or honest if better)"
        )
    a2 = np.round(np.arange(0.05, 0.451, 0.05), 3)
    ax.plot(
        100 * a2,
        [100 * selfish_mixing.solve(a).share for a in a2],
        "o-",
        color=COLORS["sm"],
        label="RANDAO selfish mixing",
    )
    _style(ax, "adversary stake / hash power (%)", "share of blocks / slots (%)")
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig
