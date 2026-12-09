# Forking the RANDAO: a review and a reproduction

[![CI](https://github.com/lakshyajain-0291/randao-fork-analysis/actions/workflows/ci.yml/badge.svg)](https://github.com/lakshyajain-0291/randao-fork-analysis/actions/workflows/ci.yml)

A write-up of Nagy, Tapolcai, Seres and Ladóczki, [*Forking the RANDAO: Manipulating Ethereum's Distributed Randomness Beacon*](https://eprint.iacr.org/2025/037) (IACR ePrint 2025/037), and **`randaosim`**, a small, tested Python simulator that reproduces its numbers.

- **Read the post:** <https://lakshyajain-0291.github.io/randao-fork-analysis/> (source: [`post/index.qmd`](post/index.qmd))
- **Check the numbers:** [`notebooks/reproduce.ipynb`](notebooks/reproduce.ipynb)

![Extra share of slots over the honest share, by attack](post/figures/gain_over_honest.svg)

## What `randaosim` does

| Module | What it is |
|---|---|
| `selfish_mixing` | Optimal selfish mixing (Alpturer & Weinberg, AFT'24) by relative value iteration, for any stake and epoch length |
| `attack_strings`, `forking` | The paper's EAS(2,1) model: selfish mixing plus the `AH·A` fork, with the slot-30 decision and the option to regret; Theorem 1's forking condition |
| `bitcoin` | Eyal & Sirer selfish mining: closed form for any γ, and a Monte Carlo of the state machine |
| `montecarlo` | Simulations of the selfish-mixing and forking policies: share, missed and reorged slots, how often each action is taken |
| `plots` | The figures in the post, including sweeps the paper does not have (proposer boost, epoch length, Bitcoin's γ) |

Dependencies: numpy and matplotlib. Everything runs on a laptop; the full test suite takes about 20 seconds.

## Quick start

```bash
git clone https://github.com/lakshyajain-0291/randao-fork-analysis.git
cd randao-fork-analysis
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
```

```python
from randaosim import selfish_mixing, forking, bitcoin

selfish_mixing.solve(0.20).share  # 0.20677... (Table 2: 20.6777%)
forking.solve(0.30).share  # 0.31616... EAS(2,1) selfish mixing + forking
bitcoin.selfish_mining_revenue(0.30, 1)  # 0.38062... (Table 2: 38.0622%)
```

Regenerate the figures with `python scripts/make_figures.py`, and preview the post with [Quarto](https://quarto.org): `quarto preview`.

## Fidelity

What reproduces and what does not (paper numbering follows the January 2025 ePrint):

| Paper item | Status |
|---|---|
| Table 2, selfish-mixing column | **Exact** to the 4 printed decimals, every α from 1% to 45% (tested) |
| Table 2, Bitcoin column (γ = 1) | **Exact** (tested) |
| Theorem 1: forking needs α ≥ 0.2 for `AH·A` | **Exact** (tested) |
| Section 4.1: EAS(2,1) beats selfish mixing "by ∼0.05 more slots" for α ≥ 0.2 | **Yes for α = 0.25–0.35** (+0.046 to +0.053 slots/epoch, tested); +0.03 at α = 0.2; slightly *below* selfish mixing for α ≥ 0.4, because EAS(2,1) uses only two tail slots |
| Figure 6: utilities of the 16 EAS(2,1) states | **Same shape and ordering** (tested); values match by eye |
| Table 2, SM + forking column (EAS(6,2)) | **Not reproduced.** We model only the `AH·A` fork. With a larger selfish-mixing tail cap our numbers converge above selfish mixing but well below the paper (α = 0.40: 43.11% vs 47.49%) |
| Figures 7, 8, 11, 12 | Analogues for our smaller model only (action mix, throughput loss); not comparable to EAS(6,2) |
| Figures 9, 10, 13; Tables 3–5 (mainnet data) | Out of scope; see the [authors' repository](https://github.com/nagyabi/forking_randao_manipulation) |
| Selfish mixing with epochs longer than 32 slots | Converges (e.g. `L = 64` for α = 0.05–0.45, tested) using log-space CDF evaluation |

## Related code

| Repository | Difference |
|---|---|
| [nagyabi/forking_randao_manipulation](https://github.com/nagyabi/forking_randao_manipulation) | The authors' artifact: mainnet scraping, detection, and the full EAS(6,2) theory (some runs take days). `randaosim` is a small, pip-installable, tested teaching version with extra sweeps. |
| [kalpturer/randao-manipulation](https://github.com/kalpturer/randao-manipulation) | Alpturer & Weinberg's selfish-mixing code in R. `randaosim` ports the model to Python and adds forking. |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Good first issues include more parameter sweeps, the EAS(6,2) fork patterns, and a cross-check against the authors' implementation.

## Authors

Aradhya Mahajan ([@Aradhya2708](https://github.com/Aradhya2708)), Shivanshu Verma ([@Shivanshu-Verma](https://github.com/Shivanshu-Verma)) and Lakshya Jain ([@lakshyajain-0291](https://github.com/lakshyajain-0291)).

## License

- Code: MIT ([LICENSE](LICENSE)).
- The post and its images: CC BY 4.0 ([LICENSE-CONTENT](LICENSE-CONTENT)).
