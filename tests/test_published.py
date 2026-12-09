"""Pin the numbers published in Nagy et al. (2025), Table 2 (ePrint 2025/037, January 2025).

Never loosen a tolerance to make a test pass: if a number stops reproducing, record it in the
README's "Fidelity" section instead.
"""

import inspect

import numpy as np
import pytest

from randaosim import bitcoin, montecarlo, plots, selfish_mixing

# alpha -> (SM [Alpturer & Weinberg], Bitcoin selfish mining with gamma = 1), in percent
TABLE2 = {
    0.01: (1.0011, 1.0099),
    0.05: (5.0483, 5.2387),
    0.10: (10.1881, 10.9194),
    0.15: (15.3996, 17.0110),
    0.20: (20.6777, 23.5165),
    0.25: (26.0247, 30.4878),
    0.30: (31.4516, 38.0622),
    0.35: (36.9735, 46.5560),
    0.40: (42.6244, 56.7442),
    0.45: (48.4918, 70.9423),
}


@pytest.mark.parametrize("alpha", sorted(TABLE2))
def test_selfish_mixing_matches_table2(alpha):
    assert 100 * selfish_mixing.solve(alpha).share == pytest.approx(TABLE2[alpha][0], abs=1e-4)


@pytest.mark.parametrize("alpha", sorted(TABLE2))
def test_bitcoin_matches_table2(alpha):
    assert 100 * bitcoin.selfish_mining_revenue(alpha, gamma=1.0) == pytest.approx(TABLE2[alpha][1], abs=5e-5)


@pytest.mark.parametrize("alpha", [0.2, 0.3])
def test_selfish_mixing_monte_carlo_within_3_sigma(alpha):
    exact = selfish_mixing.solve(alpha).share
    mc = montecarlo.simulate_selfish_mixing(alpha, n_epochs=40_000, seed=1)
    assert abs(mc.share - exact) < 3 * mc.share_stderr


@pytest.mark.parametrize(("alpha", "gamma"), [(0.3, 1.0), (0.35, 0.5), (0.4, 0.0)])
def test_bitcoin_monte_carlo_within_3_sigma(alpha, gamma):
    exact = bitcoin.selfish_mining_revenue(alpha, gamma)
    mc = bitcoin.simulate_selfish_mining(alpha, gamma, n_blocks=400_000, seed=2)
    assert abs(mc.revenue - exact) < 3 * mc.stderr


def test_alpturer_weinberg_headline_gain():
    # A&W: a 20% staker gains about +0.68 percentage points of slots.
    assert 100 * (selfish_mixing.solve(0.2).share - 0.2) == pytest.approx(0.68, abs=0.005)


def test_zero_stake_and_myopic_policy_is_worse():
    assert selfish_mixing.solve(0.0).share == 0.0
    opt = montecarlo.simulate_selfish_mixing(0.3, n_epochs=20_000, seed=3)
    myopic = montecarlo.simulate_selfish_mixing(0.3, n_epochs=20_000, seed=3, values=np.zeros(33))
    assert myopic.share < opt.share + 3 * opt.share_stderr


def test_selfish_mixing_l16_alpha02():
    # 20.7993 is this model's L = 16 value. Table 2 (20.6777) is the L = 32 value;
    # the Monte Carlo check below is the independent comparison.
    res = selfish_mixing.solve(0.2, L=16)
    assert 100 * res.share == pytest.approx(20.7993, abs=1e-4)
    mc = montecarlo.simulate_selfish_mixing(0.2, n_epochs=40_000, seed=4, L=16)
    assert abs(mc.share - res.share) < 3 * mc.share_stderr


@pytest.mark.parametrize("alpha", [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45])
def test_selfish_mixing_l64_converges(alpha):
    res = selfish_mixing.solve(alpha, L=64)
    assert res.L == 64
    assert np.isfinite(res.values).all()
    assert res.share > alpha


def test_selfish_mixing_l64_monte_carlo_within_3_sigma():
    exact = selfish_mixing.solve(0.2, L=64).share
    mc = montecarlo.simulate_selfish_mixing(0.2, n_epochs=40_000, seed=5, L=64)
    assert abs(mc.share - exact) < 3 * mc.share_stderr


def test_epoch_length_plot_includes_l64():
    default_ls = inspect.signature(plots.epoch_length).parameters["Ls"].default
    assert 64 in default_ls
