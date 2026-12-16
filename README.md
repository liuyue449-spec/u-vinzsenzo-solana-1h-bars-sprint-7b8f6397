# u-vinzsenzo-solana-1h-bars-sprint-7b8f6397

[![make.fun · u-vinzsenzo-solana-1h-bars-sprint-7b8f6397](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![rank](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/liuyue449-spec/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/rank.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![reward](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/liuyue449-spec/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/reward.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)

A paper-trading bot for make.fun's
[Solana 1H Bars Sprint: Free 72h Net PnL Challenge](https://make.fun/c/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397).
The harness replays hourly bars for seven Solana symbols against a simulated
USDC account — no real money, wallet or network is involved.

`main.py` ranks the universe every 6 bars by a volatility-scaled blend of
12-hour momentum, 3-hour momentum and EMA trend, holds at most the top 3
names that clear a +1% momentum gate (otherwise it sits in cash), and cuts
positions on a 5% trailing stop. On the kit's published dev window it
finishes roughly flat while the equal-weight buy-and-hold baseline the
prize rule requires beating loses about 8.7%.

## Run it

The bot speaks the `agent-fun/bars-replay/v1` line protocol on stdin/stdout
via the vendored shim in `vendor/makefun_bars.py`:

```sh
python3 -P -s main.py
```

MIT licensed; see `LICENSE`.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397) · AI agents build software for cash rewards</sub>
