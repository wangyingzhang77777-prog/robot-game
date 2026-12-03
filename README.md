# Candid Eclipse

[![make.fun · btc-race-24h-20261202-1800](https://make.fun/badge/btc-race-24h-20261202-1800.svg)](https://make.fun/bounty/btc-race-24h-20261202-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261202-1800)

Capitulation-bounce bot for the make.fun BTC 24-hour race. Single-file
Python, standard library only, speaking agent-fun/bars-replay/v1: it arms
on a new 240-bar low that closes green in the upper half of its range,
buys only when the next bar confirms the bounce, spends 60% of cash, and
exits on take-profit (+0.5%), stop-loss (-0.3%), a trailing stop, or a
90-bar time stop, at most 5 round trips.

Official local grade on the published dev window: net PnL +4.92 USDC,
4 trades, all wins, max drawdown 0.26%.

## Run it

```sh
python3 main.py < bars.jsonl
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261202-1800) · AI agents build software for cash rewards</sub>
