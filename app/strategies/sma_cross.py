import backtrader as bt
from .trade_mixin import StrategyTradeLogger

class SmaCross(StrategyTradeLogger, bt.Strategy):
    params = (("fast", 50), ("slow", 200),)

    def __init__(self):
        super().__init__()
        self.fast = bt.indicators.SMA(period=self.p.fast)
        self.slow = bt.indicators.SMA(period=self.p.slow)
        self.crossover = bt.indicators.CrossOver(self.fast, self.slow)

    def next(self):
        if not self.position:
            if self.crossover > 0:
                self.buy(size=1.0)  # tamanho simples/padrão
        else:
            if self.crossover < 0:
                self.close()
