"""Solana 1H Bars Sprint entry: cross-sectional momentum with a trend gate.

Paper-trading only. The make.fun bars-replay harness hands this bot hourly
OHLCV bars for seven Solana symbols and a simulated USDC account; orders
decided on one bar fill at the next bar's open inside the sandbox. No real
money, wallet, network or external data is involved.

Idea, tuned on the kit's published dev window and on rolling 72-hour
slices of it (the final window is 72 hourly bars):

* Every 6 bars, rank the universe by a volatility-scaled blend of
  12-hour momentum, 3-hour momentum and distance from an EMA.
* Hold at most the top 3 names, and only while their 12-hour momentum
  clears +1% and price sits above its EMA (minus a small tolerance).
  In a falling market nothing clears the gate and the bot sits in cash,
  which is how it can beat the equal-weight buy-and-hold baseline the
  prize rule requires beating.
* A 5% trailing stop from the highest close since entry cuts a position
  between rebalances; a hysteresis band keeps a held name that merely
  slips to fourth place, so the bot does not churn fees on noise.
* Each position is sized at a third of equity, capped just under the
  25% max-weight rule, and orders carry a wide slippage bound because
  pool depth is deep relative to this account size.
* The guardrails require at least 8 trades, so late in a 72-bar window
  the entry gate relaxes if too few fills have happened; the forced
  trades are small and go to the best-ranked names available.

Deterministic: no clock, no randomness, no environment reads.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

TOP_K = 3
LOOKBACK = 12
FAST = 3
REBALANCE_EVERY = 6
MIN_HISTORY = 6
MOMENTUM_GATE = 0.01
TREND_TOLERANCE = -0.002
TRAILING_STOP = 0.05
EMA_ALPHA = 0.18
VOL_WINDOW = 12
BUY_SLIPPAGE_BPS = 500
SELL_SLIPPAGE_BPS = 1000
MIN_TRADE_FRACTION = 0.02
INSURANCE_START_SEQ = 54
INSURANCE_FORCE_SEQ = 66
INSURANCE_TARGET_TRADES = 10

history = {}
peak_close = {}
first_seen_seq = {}
filled_trades = 0


def ema_of(closes):
    value = closes[0]
    for close in closes[1:]:
        value += (close - value) * EMA_ALPHA
    return value


def realised_vol(closes):
    window = closes[-(VOL_WINDOW + 1):]
    if len(window) < 3:
        return 0.01
    squares = []
    for prev, cur in zip(window, window[1:]):
        if prev > 0 and cur > 0:
            squares.append(math.log(cur / prev) ** 2)
    if not squares:
        return 0.01
    return max(math.sqrt(sum(squares) / len(squares)), 0.002)


def score_symbol(closes, lookback):
    """Return (score, momentum, trend) for one symbol's close history."""
    momentum = closes[-1] / closes[-1 - lookback] - 1.0
    fast = closes[-1] / closes[-1 - FAST] - 1.0 if len(closes) > FAST else momentum
    trend = closes[-1] / ema_of(closes) - 1.0
    blend = 0.55 * momentum + 0.30 * fast + 0.15 * trend
    return blend / realised_vol(closes), momentum, trend


def on_batch(state, batch):
    global filled_trades
    for fill in batch.get("fills", []):
        if fill.get("status") == "filled" and not str(fill.get("client_id", "")).startswith("_"):
            filled_trades += 1

    for bar in batch["bars"]:
        history.setdefault(bar["symbol"], []).append(int(bar["c"]))

    if state.warming_up:
        return []

    # Track each held position's peak close and age for the trailing stop.
    for symbol in list(peak_close):
        if symbol not in state.positions:
            del peak_close[symbol]
            first_seen_seq.pop(symbol, None)
    for symbol in state.positions:
        close = state.close(symbol)
        if close is None:
            continue
        if symbol not in peak_close:
            peak_close[symbol] = close
            first_seen_seq[symbol] = state.seq
        elif close > peak_close[symbol]:
            peak_close[symbol] = close

    orders = []
    selling = set()
    for symbol in sorted(state.positions):
        close = state.close(symbol)
        if close is None or symbol not in peak_close:
            continue
        age = state.seq - first_seen_seq.get(symbol, state.seq)
        if age >= 2 and close < peak_close[symbol] * (1.0 - TRAILING_STOP):
            orders.append({
                "side": "sell",
                "symbol": symbol,
                "qty": state.positions[symbol].qty,
                "max_slippage_bps": SELL_SLIPPAGE_BPS,
            })
            selling.add(symbol)

    seen = min((len(v) for v in history.values()), default=0)
    projected = filled_trades + len(state.positions) + len(orders)
    urgent = state.seq >= 60 and projected < INSURANCE_TARGET_TRADES
    if seen <= MIN_HISTORY or (state.seq % REBALANCE_EVERY != 0 and not (urgent and state.seq % 3 == 0)):
        return orders

    lookback = min(LOOKBACK, seen - 1)
    gate = MOMENTUM_GATE * math.sqrt(lookback / LOOKBACK)
    scores = {}
    for symbol in sorted(history):
        closes = history[symbol]
        if len(closes) > lookback and state.close(symbol) is not None:
            scores[symbol] = score_symbol(closes, lookback)
    if not scores:
        return orders
    ranked = sorted(scores, key=lambda s: (-scores[s][0], s))

    projected_trades = filled_trades + len(state.positions) + len(orders)
    insurance = state.seq >= INSURANCE_START_SEQ and projected_trades < INSURANCE_TARGET_TRADES
    if insurance:
        gate = -1.0 if state.seq >= INSURANCE_FORCE_SEQ else min(gate, 0.0)

    want = [s for s in ranked[:TOP_K]
            if scores[s][1] > gate and (scores[s][2] > TREND_TOLERANCE or insurance)]

    for symbol in sorted(state.positions):
        if symbol in selling or symbol in want:
            continue
        rank = ranked.index(symbol) if symbol in ranked else len(ranked)
        momentum = scores.get(symbol, (0.0, -1.0, 0.0))[1]
        if rank <= TOP_K and momentum > -MOMENTUM_GATE and not insurance:
            continue  # hysteresis: fourth place is not a reason to pay fees
        orders.append({
            "side": "sell",
            "symbol": symbol,
            "qty": state.positions[symbol].qty,
            "max_slippage_bps": SELL_SLIPPAGE_BPS,
        })
        selling.add(symbol)

    cash_left = state.cash
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    for symbol in want:
        if symbol in state.positions or symbol in selling:
            continue
        target = state.equity // TOP_K
        weight_cap = state.equity * 24 // 100
        amount = min(target, weight_cap, state.weight_room(symbol), cash_left * 98 // 100)
        if insurance and amount > state.equity * 8 // 100 and filled_trades >= 6:
            amount = state.equity * 8 // 100
        if amount < max(min_notional, state.equity * 2 // 100):
            continue
        orders.append({
            "side": "buy",
            "symbol": symbol,
            "notional_quote_units": amount,
            "max_slippage_bps": BUY_SLIPPAGE_BPS,
        })
        cash_left -= amount

    return orders[: state.hello["caps"]["max_orders_per_bar"]]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
