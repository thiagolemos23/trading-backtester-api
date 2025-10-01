import backtrader as bt
from .trade_mixin import StrategyTradeLogger

class Momentum(StrategyTradeLogger, bt.Strategy):
    """
    Estratégia de momentum simples:
    - Calcula ROC (Rate of Change) de N períodos.
    - Compra quando ROC > limiar (threshold).
    - Sai quando ROC <= limiar.
    """
    params = (("lookback", 100), ("threshold", 0.0),)

    def __init__(self):
        super().__init__()
        # Rate of Change aproximado: (close / close[-lookback] - 1)
        self.roc = bt.indicators.RateOfChange(period=self.p.lookback)

    def next(self):
        current_roc = float(self.roc[0]) if self.roc[0] is not None else 0.0

        if not self.position:
            if current_roc > self.p.threshold:
                self.buy(size=1.0)
        else:
            if current_roc <= self.p.threshold:
                self.close()
