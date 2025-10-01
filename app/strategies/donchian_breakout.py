import backtrader as bt
from .trade_mixin import StrategyTradeLogger

class DonchianBreakout(StrategyTradeLogger, bt.Strategy):
    params = dict(upper=20, lower=10, risk_pct=0.01, atr_period=14)

    def __init__(self):
        # inicializa o mixin também
        super().__init__()
        self.dc_high = bt.indicators.Highest(self.data.high, period=self.p.upper)
        self.dc_low = bt.indicators.Lowest(self.data.low, period=self.p.lower)
        self.atr = bt.indicators.ATR(self.data, period=self.p.atr_period)

    def next(self):
        if not self.position:
            if self.data.close[0] > self.dc_high[-1]:
                cash = self.broker.get_cash()
                risk = cash * self.p.risk_pct
                stop_dist = float(self.atr[0]) if self.atr[0] is not None else 0.0
                size = max(0, int(risk / stop_dist)) if stop_dist > 0 else 0
                if size > 0:
                    self.buy(size=size)
        else:
            if self.data.close[0] < self.dc_low[-1]:
                self.close()
