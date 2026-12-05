# Methodology: producer prices and consumer inflation

**Question.** Can producer price movements (IPPI) anticipate consumer inflation (IPC) in Morocco?

**Short answer.** Not in a robust way with the data available so far.

![Economic findings: metrics, p-values by lag and verdict](assets/economic-findings.svg)

## Data

| | |
|---|---|
| Script | [`analysis/causalite.py`](../analysis/causalite.py), run after `dbt build` |
| Output | `web/assets/donnees_causalite.json`, read by the dashboard (pages *Corrélations et décalages* and *Tests de causalité*) |
| IPC | `raw.int_ipc_mensuel`, national index, base 2017 = 100 |
| IPPI | `raw.int_ippi_mensuel`, section C (manufacturing excluding oil refining), base 2018 = 100 |
| Period | April 2020 (new IPC base) to October 2026: **79 months** |
| Missing values | 5 Decembers taken from the HCP annual bulletins; **10 IPC months interpolated** (linear on the log of the index) |

## Tests

| Test | Specification | Result |
|---|---|---|
| Correlation by lag | Monthly log change of IPC(t) vs IPPI(t − k), k = 0…12 | Weak everywhere. Maximum **0.22** at k = 5 |
| Granger | Monthly changes (one differencing), IPPI → IPC, lags 1…12, F test | **Not significant** at any lag (all p > 0.09) |
| Toda-Yamamoto | Log levels, VAR(p + d_max) with d_max = 2, p chosen by AIC (p = 12), Wald test on the first p lags | IPPI → IPC p < 0.001 **and** IPC → IPPI p = 0.004 |
| Robustness | Same Toda-Yamamoto test for p = 1…12 | Significant (p < 0.05) for **6 of 12** choices (p = 4, 6, 8, 9, 11, 12) |

## Reading the results

1. Correlations stay below 0.25 at every lag: there is no clear delay after which consumer prices
   follow producer prices.
2. The classic Granger test finds nothing.
3. The Toda-Yamamoto test is significant in **both** directions. With 79 observations and a VAR of
   order 14 (12 + 2), the model is close to overfitting, so this does not identify a direction.
4. The significance comes and goes with the number of lags. The script's rule labels this
   `faible_non_robuste` (weak, not robust): Toda-Yamamoto significant, but for less than 75 % of the
   lag choices.

**Conclusion.** The data shows no robust transmission from producer to consumer prices. Granger
causality is about predictive power, not economic causation, and none of these tests proves a
causal mechanism. A longer history and the official IPPI section weights would be needed to settle
the question.

## Quarterly view

The *Tests de causalité* page also runs Granger tests live on the quarterly table `mart_causalite`
(IPC, IPPI, IPI, ICE export). These rely on about 23 quarters, and the first quarter of 2020 mixes
the old and new IPC bases (see [limitations.md](limitations.md)). Treat them as exploratory.

## Reproduce

```bash
python analysis/causalite.py
```

The script prints the results as JSON and rewrites `web/assets/donnees_causalite.json` with the computation date.
