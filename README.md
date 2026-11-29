# IMC Prosperity 3: Algorithmic & Manual Trading

**56th of 12,621 teams globally · 18th in the US · 7th worldwide in manual trading** (April 2025)

[IMC Prosperity](https://prosperity.imc.com) is IMC Trading's global trading competition. Over five rounds, new products are added to a simulated exchange. Each team submits a Python algorithm that trades against the exchange's bots and also solves a manual-trading puzzle each round. This repo has our team's algorithms, the backtester and visualizer we built to test them, and our manual-round analysis.

## Algorithmic strategies

The final submission is [`algorithmic_trading/round5/SUBMISSION_R5.py`](algorithmic_trading/round5/SUBMISSION_R5.py). Each product is configured in one `ProductData` class and routed to a strategy by type.

| Products | Strategy |
|---|---|
| **Rainforest Resin** | Market making around a fixed fair value of 10,000 |
| **Kelp** | Market making around a 15-tick simple moving average |
| **Squid Ink** | Market making around a weighted moving average that leans heavily on the latest price |
| **Picnic Baskets 1 & 2** (Croissants, Jams, Djembes) | Basket arbitrage: price each basket from its components and trade when the basket moves past the components' value by a set threshold (70 for Basket 1, 35 for Basket 2), then trade the components to stay hedged. Components that aren't needed for hedging are market-made around a mean-reverting fair value |
| **Volcanic Rock Vouchers** (5 strikes) | Options trading: back out Black–Scholes implied volatility for each strike, fit a rolling parabolic volatility smile in moneyness log(K/S)/√T, trade each voucher against its smile-implied fair value, and delta-hedge the book with Volcanic Rock |
| **Magnificent Macarons** | Regime model on the sunlight index and sugar price: during a sustained low-sunlight stretch with rising sugar, sell locally and convert from the foreign market whenever the local bid beats the import cost (ask + transport fees + tariff); otherwise, market-make around a mean-reverting fair value tilted by sugar's deviation from its average |

Shared execution logic used across products:

- **Market taking:** buy any ask below fair value and sell any bid above it, up to position limits. When inventory passes a threshold, trade at fair value to reduce it.
- **Inventory-aware market making:** quote at fair value ± a base edge. When the position gets large, quote the side that would grow it further away and quote the side that reduces it at fair value, so inventory drifts back toward flat.

## Manual trading

| Round | Problem | Approach |
|---|---|---|
| 1 | Currency arbitrage across four currencies | Searched every exchange path of up to five trades for the most profitable cycle back to SeaShells |
| 2 & 4 | Picking containers whose payoff is split among every team that picks them | Modeled how other teams' choices shift payoffs and iterated toward the equilibrium |
| 3 | Two-bid auction against an unknown reserve price | Maximized expected profit over pairs of bids given the reserve-price distribution |

## Backtester and visualizer

We built our own backtester and log visualizer to iterate on strategies between rounds:

- **`backtester/`** replays historical order books and trades, matches our orders against the book and against market trades, enforces position limits, tracks PnL, and writes a detailed log for each run.
- **`visualizer/`** is a Streamlit app that loads a backtest log and charts PnL, positions, the order book, and submitted and filled orders over time.

### Running the backtester

1. From the repo root, edit `backtester/backtest_config.py` to point at the trader you want to test and the data files to replay:
   ```python
   from algorithmic_trading.tutorial.Trader import Trader
   ```
   ```python
   'prices': "data/imc_prosperity_3/round0/prices_round_0_day_-2.csv",
   'trades': "data/imc_prosperity_3/round0/trades_round_0_day_-2.csv"
   ```
2. Run it:
   ```bash
   python backtester/runner.py
   ```
3. Logs are written to `backtester/logs/`, named by timestamp (for example `20250319_144322.log`).

### Running the visualizer

```bash
pip install -r visualizer/requirements.txt
streamlit run visualizer/app2.py
```

Upload a log file from `backtester/logs/` to explore the run.

## Repo layout

```
algorithmic_trading/   round-by-round trading algorithms and research notebooks (round1–round5, tutorial)
manual_trading/        manual-round analysis notebooks
backtester/            order-matching backtest engine and PnL tracking
visualizer/            Streamlit app for exploring backtest logs
data/                  historical price and trade data from Prosperity 1–3
```

## Team

Jake Silver, Anuraag Pandhi, Lavan Vivekanandasarma, and Shlok Dholakia.

## Acknowledgements

We studied these open-source writeups from past competitions while preparing:

- [jmerle's IMC Prosperity 3 backtester](https://github.com/jmerle/imc-prosperity-3-backtester)
- Prosperity 2: [ericcccsliu](https://github.com/ericcccsliu/imc-prosperity-2) (2nd), [jmerle](https://github.com/jmerle/imc-prosperity-2) (9th), [pe049395](https://github.com/pe049395/IMC-Prosperity-2024) (13th), [cpartridge18](https://github.com/cpartridge18/prosperity-24), [AcreixYuan](https://github.com/AcreixYuan/IMC-Prosperity-2), [davidteather](https://github.com/davidteather/imc-prosperity-2024)
- Prosperity 1: [Stanford Cardinal](https://github.com/ShubhamAnandJain/IMC-Prosperity-2023-Stanford-Cardinal) (2nd), [MichalOkon](https://github.com/MichalOkon/imc_prosperity), [nicolassinott](https://github.com/nicolassinott/IMC_Prosperity)
