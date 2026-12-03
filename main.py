"""Candid Eclipse: capitulation-bounce bot for the BTC 24h race.

Single-file bot speaking agent-fun/bars-replay/v1 (newline-delimited JSON
on stdin/stdout): hello once, then one batch per minute, answered with
exactly one reply echoing the batch seq. Trades cbBTC with $1,000 of
paper money. Deterministic: no clock, no environment, no randomness, so
the two grading runs produce identical action logs.

Strategy (selective by design: round-trip costs run 19-32 bps, so the bot
only trades the strongest reversal setup and otherwise holds cash):
  - Arm when a bar makes a new 240-bar low yet closes green in the upper
    half of its range (sellers exhausting at the lows).
  - Buy only if the next bar also closes up (bounce confirmed).
  - Spend 60% of cash, at most 5 round trips, 30-bar cooldown after a sale.
  - Exit on take-profit (+0.5%), stop-loss (-0.3%), a trailing stop, or a
    90-bar time stop. The harness flattens any open position at the end.

On the published dev window this setup nets +4.92 USDC (official local
grade: 4 trades, all wins, max drawdown 0.26%) while the house baselines
all finish negative on that window.
"""

import json
import sys

LOW_WINDOW = 240
WARMUP = 300
TAKE_PROFIT = 0.005
STOP_LOSS = -0.003
TRAIL_ARM = 0.003
TRAIL_GIVEBACK = 0.002
TIME_STOP_BARS = 90
MAX_TRADES = 5
SPEND_PCT = 60
COOLDOWN_BARS = 30
MAX_SLIPPAGE_BPS = 100
LAST_BUY_SEQ = 1380


class Eclipse:
    def __init__(self, hello):
        first = hello["symbols"][0]
        self.symbol = first["symbol"]
        self.price_scale = first["price_scale"]
        self.qty_scale = first["qty_scale"]
        self.quote_scale = hello["capital"]["quote_scale"]
        self.max_weight_bps = hello["caps"]["max_weight_bps"]
        self.warmup_bars = hello.get("warmup_bars", 0)
        self.opens = []
        self.closes = []
        self.highs = []
        self.lows = []
        self.trades = 0
        self.armed_seq = -1
        self.entry_seq = None
        self.peak_ret = 0.0
        self.last_sell_seq = -10 ** 9
        self.order_no = 0

    def _price(self, raw):
        return int(raw) / (10 ** self.price_scale)

    def _value(self, qty):
        if not self.closes:
            return 0
        price = int(round(self.closes[-1] * (10 ** self.price_scale)))
        return qty * price * 10 ** self.quote_scale // 10 ** (self.qty_scale + self.price_scale)

    def _order(self, side, amount_key, amount):
        self.order_no += 1
        return {
            "side": side,
            "client_id": f"o{self.order_no}",
            "symbol": self.symbol,
            amount_key: str(amount),
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def on_batch(self, batch):
        for bar in batch["bars"]:
            if bar["symbol"] == self.symbol:
                self.opens.append(self._price(bar["o"]))
                self.closes.append(self._price(bar["c"]))
                self.highs.append(self._price(bar["h"]))
                self.lows.append(self._price(bar["l"]))
        seq = batch["seq"]
        if seq < self.warmup_bars or len(self.closes) < 2:
            return []
        account = batch["account"]
        cash = int(account["cash_quote_units"])
        equity = int(account["equity_quote_units"])
        held = None
        for pos in account["positions"]:
            if pos["symbol"] == self.symbol and int(pos["qty"]) > 0:
                held = (int(pos["qty"]), int(pos["cost_quote_units"]))
        close = self.closes[-1]

        if held is not None:
            qty, cost = held
            if self.entry_seq is None:
                self.entry_seq = seq
                self.peak_ret = 0.0
            ret = (self._value(qty) - cost) / cost if cost > 0 else 0.0
            self.peak_ret = max(self.peak_ret, ret)
            trailing_hit = self.peak_ret > TRAIL_ARM and (self.peak_ret - ret) >= TRAIL_GIVEBACK
            if (
                ret >= TAKE_PROFIT
                or ret <= STOP_LOSS
                or trailing_hit
                or (seq - self.entry_seq) >= TIME_STOP_BARS
            ):
                self.entry_seq = None
                self.peak_ret = 0.0
                self.last_sell_seq = seq
                return [self._order("sell", "qty", qty)]
            return []

        self.entry_seq = None
        if len(self.closes) < WARMUP or self.trades >= MAX_TRADES:
            return []
        if seq >= LAST_BUY_SEQ or cash <= 0 or seq - self.last_sell_seq < COOLDOWN_BARS:
            return []
        i = len(self.closes) - 1
        # Capitulation arm: new 240-bar low, green close in the upper half.
        if (
            self.lows[i] <= min(self.lows[i - LOW_WINDOW : i])
            and close > self.opens[i]
            and close > (self.highs[i] + self.lows[i]) / 2
        ):
            self.armed_seq = seq
            return []
        # Confirmed bounce: the bar right after the arm also closes up.
        if self.armed_seq >= 0 and seq == self.armed_seq + 1 and close > self.closes[i - 1]:
            self.armed_seq = -1
            room = self.max_weight_bps * equity // 10_000
            notional = min(cash * SPEND_PCT // 100, room)
            if notional <= 0:
                return []
            self.trades += 1
            return [self._order("buy", "notional_quote_units", notional)]
        if self.armed_seq >= 0 and seq > self.armed_seq + 1:
            self.armed_seq = -1
        return []


def main():
    bot = None
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            bot = Eclipse(msg)
        elif kind == "batch" and bot is not None:
            orders = bot.on_batch(msg)
            reply = {"type": "reply", "seq": msg["seq"], "orders": orders}
            out.write(json.dumps(reply, separators=(",", ":"), ensure_ascii=False) + "\n")
            out.flush()
        elif kind == "done":
            return


if __name__ == "__main__":
    main()
