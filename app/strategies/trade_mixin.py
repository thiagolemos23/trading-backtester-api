from __future__ import annotations
import backtrader as bt

class StrategyTradeLogger:
    """
    Mixin para registrar trades em qualquer Strategy.
    Guarda em self.trade_log uma lista de dicts:
    {entry_dt, exit_dt, entry_price, exit_price, size, pnl, return}
    """

    def __init__(self, *args, **kwargs):
        # IMPORTANTÍSSIMO: chamar o __init__ das superclasses
        super().__init__(*args, **kwargs)
        self.trade_log = []

    def notify_order(self, order: bt.Order):
        # Mantido vazio; útil para depuração se quiser logar estados de ordem.
        pass

    def notify_trade(self, trade: bt.Trade):
        """Registra um trade no fechamento."""
        if not trade.isclosed:
            return

        # Datas de abertura/fechamento (com fallbacks seguros)
        entry_dt = None
        exit_dt = None
        try:
            entry_dt = trade.dtopen.datetime().date()
        except Exception:
            try:
                entry_dt = self.data.datetime.date(0)
            except Exception:
                pass

        try:
            exit_dt = trade.dtclose.datetime().date()
        except Exception:
            try:
                exit_dt = self.data.datetime.date(0)
            except Exception:
                pass

        entry_price = float(trade.price) if trade.price is not None else None
        # usar close atual como proxy para saída caso necessário
        try:
            exit_price = float(self.data.close[0])
        except Exception:
            exit_price = None

        size = float(trade.size) if trade.size is not None else 0.0
        pnl = float(trade.pnlcomm) if trade.pnlcomm is not None else float(trade.pnl or 0.0)

        ret = None
        if entry_price and exit_price:
            try:
                direction = 1.0 if size > 0 else -1.0
                ret = direction * ((exit_price / entry_price) - 1.0)
            except Exception:
                pass

        self.trade_log.append({
            "entry_dt": entry_dt,
            "exit_dt": exit_dt,
            "entry_price": entry_price,
            "exit_price": exit_price,
            "size": size,
            "pnl": pnl,
            "return": ret,
        })
