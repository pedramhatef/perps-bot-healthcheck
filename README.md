# perps-bot-healthcheck

Static analysis for crypto perpetual-futures trading bots. It scans a
codebase for bug classes that survive code review but surface in
production — the kind that quietly leak PnL or wedge a live bot.

Each finding links to a write-up explaining the failure mode and the fix.

```
pip install perps-bot-healthcheck
perps-healthcheck ./path/to/bot
```

## Why

Perp bots fail in ways a linter never catches: an order resubmitted
blindly after a timeout, a safety flag that never clears, TP/SL math with
no fee modeling. These are logic bugs, not syntax bugs. This tool encodes
failure modes seen in real production trading systems as targeted checks.

## Checks (v0.1)

### `blind-resubmit-on-timeout` — high

An order is re-submitted inside a timeout or exception handler without
first confirming whether the original order landed. When the first
request actually succeeded but the response was lost, the bot doubles its
position size.

```python
# flagged
try:
    return client.place_order(market, size)
except TimeoutError:
    return client.place_order(market, size)   # did the first one land?
```

```python
# clean
try:
    return client.place_order(market, size)
except TimeoutError:
    existing = client.fetch_order(market)
    if existing and existing.status == "OPEN":
        return existing
    return client.place_order(market, size)
```

### `sticky-safety-block` — medium

A guard flag is set `True` to prevent concurrent entries but is never
reset to a falsey value outside of initialization. One incomplete trade
lifecycle leaves the flag stuck and the bot refuses all further entries.

```python
# flagged
self.in_flight = True
order = self.client.place_order(market, size)
self.set_tp_sl(order)
# in_flight never reset — next entry raises "already in flight" forever
```

```python
# clean
self.in_flight = True
try:
    order = self.client.place_order(market, size)
    self.set_tp_sl(order)
finally:
    self.in_flight = False
```

## Usage

```
perps-healthcheck ./bot              # scan a directory
perps-healthcheck bot/runner.py      # scan a single file
perps-healthcheck ./bot --json       # machine-readable output
perps-healthcheck ./bot -o report.txt
```

Exit code is non-zero when any high-severity finding is present, so it
drops straight into CI.

## Development

```
pip install -e .
python3 -m pytest tests/ -q
```

## Author

Built by Pedram Hatef. I audit and debug crypto perpetual-futures
trading bots — dYdX, Hyperliquid, Binance Futures.
https://pedramhatef.dev

MIT licensed.
