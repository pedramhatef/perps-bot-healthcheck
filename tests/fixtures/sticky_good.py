class BtcRunner:
    def __init__(self):
        self.in_flight = False

    def enter(self, signal):
        if self.in_flight:
            raise RuntimeError("BTC script already in flight")
        self.in_flight = True
        try:
            order = self.client.place_order(signal.market, signal.size)
            self._await_fill(order)
            self.set_tp_sl(order)
        finally:
            self.in_flight = False
