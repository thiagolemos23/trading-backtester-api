# app/services/backtest_engine.py
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

import pandas as pd
import backtrader as bt
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import Backtest, DailyPosition, Metric, Price, Symbol, Trade
from ..utils.logging import logger
from ..strategies.sma_cross import SmaCross
from ..strategies.donchian_breakout import DonchianBreakout
from ..strategies.momentum import Momentum

STRATEGIES: Dict[str, Any] = {
    "sma_cross": SmaCross,
    "donchian": DonchianBreakout,
    "momentum": Momentum,
}

class PandasData_BT(bt.feeds.PandasData):
    params = (
        ("datetime", None),
        ("open", "open"),
        ("high", "high"),
        ("low", "low"),
        ("close", "close"),
        ("volume", "volume"),
        ("openinterest", None),
    )

def _ensure_datetime_index(df: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index, utc=False, errors="coerce")
    try:
        if df.index.tz is not None:
            df.index = df.index.tz_localize(None)
    except Exception:
        pass
    df.sort_index(inplace=True)
    return df

def _load_prices_from_db(
    db: Session,
    ticker: str,
    start: Optional[date],
    end: Optional[date],
) -> pd.DataFrame:
    sym: Optional[Symbol] = db.query(Symbol).filter(Symbol.ticker == ticker).first()
    if not sym:
        raise ValueError(f"Ticker '{ticker}' não encontrado na tabela symbols.")

    q = db.query(Price).filter(Price.symbol_id == sym.id)
    if start:
        q = q.filter(Price.date >= start)
    if end:
        q = q.filter(Price.date <= end)
    rows: List[Price] = q.order_by(Price.date.asc()).all()
    if not rows:
        raise ValueError("Sem dados de preço no banco para o período solicitado.")

    df = pd.DataFrame(
        [
            {
                "date": r.date,
                "open": float(r.open),
                "high": float(r.high),
                "low": float(r.low),
                "close": float(r.close),
                "volume": float(r.volume) if r.volume is not None else 0.0,
            }
            for r in rows
        ]
    )
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df.set_index("date", inplace=True)
    return _ensure_datetime_index(df)

# ---------- Analyzers auxiliares ----------
class TradeLogger(bt.Analyzer):
    """
    Registra trades fechados. Se o Backtrader reportar size=0, tentamos extrair do
    histórico; se ainda assim ficar 0, inferimos mais tarde via PnL/Δpreço.
    """
    def __init__(self):
        self.trades: List[dict] = []

    def notify_trade(self, trade):
        if trade.isclosed:
            entry_price = float(trade.price)

            # tenta obter size
            size_bt = float(getattr(trade, "size", 0.0) or 0.0)
            try:
                if (not size_bt) and getattr(trade, "history", None):
                    for h in trade.history:
                        ev = getattr(h, "event", None)
                        if ev and getattr(ev, "size", 0):
                            size_bt = float(abs(ev.size))
                            break
            except Exception:
                pass

            # preço de saída
            if size_bt:
                exit_price = entry_price + (float(trade.pnlcomm) / size_bt)
            else:
                exit_price = entry_price  # ajustaremos na etapa de persistência se preciso

            self.trades.append({
                "entry_dt": bt.num2date(trade.dtopen),
                "exit_dt": bt.num2date(trade.dtclose),
                "size": float(abs(size_bt)),               # pode estar 0 aqui
                "entry_price": float(entry_price),
                "exit_price": float(exit_price),
                "pnl": float(trade.pnlcomm),
            })

class EquityLogger(bt.Analyzer):
    def __init__(self):
        self.records: List[dict] = []

    def next(self):
        self.records.append({
            "date": self.strategy.datetime.date(0),
            "equity": float(self.strategy.broker.getvalue()),
            "cash": float(self.strategy.broker.get_cash()),
            "position_size": float(self.strategy.position.size),
        })

# ---------- Backtest principal ----------
def run_backtest_task(backtest_id: int) -> None:
    db: Session = SessionLocal()
    try:
        bt_row: Optional[Backtest] = db.query(Backtest).filter(Backtest.id == backtest_id).first()
        if not bt_row:
            logger.error({"event": "backtest_not_found", "id": backtest_id})
            return

        bt_row.status = "running"
        db.commit()
        logger.info({"event": "backtest_start", "id": bt_row.id, "ticker": bt_row.ticker})

        df = _load_prices_from_db(db, ticker=bt_row.ticker, start=bt_row.start_date, end=bt_row.end_date)

        cerebro = bt.Cerebro(stdstats=False)
        initial_cash = float(bt_row.initial_cash or 100000.0)
        cerebro.broker.setcash(initial_cash)
        if bt_row.commission is not None:
            try:
                cerebro.broker.setcommission(commission=float(bt_row.commission))
            except Exception:
                pass

        cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe",
                            timeframe=bt.TimeFrame.Days, annualize=True, riskfreerate=0.0)
        cerebro.addanalyzer(bt.analyzers.DrawDown, _name="dd")
        cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="ta")
        cerebro.addanalyzer(TradeLogger, _name="trade_logger")
        cerebro.addanalyzer(EquityLogger, _name="equity_logger")

        cerebro.adddata(PandasData_BT(dataname=df))

        strat_cls = STRATEGIES.get(bt_row.strategy_type)
        if strat_cls is None:
            raise ValueError(f"Unknown strategy_type: {bt_row.strategy_type}")
        params: Dict[str, Any] = bt_row.strategy_params_json or {}
        cerebro.addstrategy(strat_cls, **params)

        results = cerebro.run()
        strat = results[0]
        portfolio_value = float(cerebro.broker.getvalue())

        sharpe = None
        max_dd = None
        win_rate = None
        avg_trade_return = None

        try:
            val = strat.analyzers.sharpe.get_analysis().get("sharperatio", None)
            if val is not None:
                sharpe = float(val)
        except Exception:
            pass

        try:
            dd_info = strat.analyzers.dd.get_analysis()
            max_dd_val = dd_info.get("max", {}).get("drawdown", None)
            if max_dd_val is not None:
                max_dd = float(max_dd_val) / 100.0  # fração positiva
        except Exception:
            pass

        try:
            ta = strat.analyzers.ta.get_analysis() or {}
            total_closed = (ta.get("total") or {}).get("closed", 0) or 0
            winners = (ta.get("won") or {}).get("total", 0) or 0
            if total_closed:
                win_rate = winners / total_closed
            avg_pnl_cash = (
                ((ta.get("pnl") or {}).get("net") or {}).get("average")
                or ((ta.get("pnl") or {}).get("gross") or {}).get("average")
            )
            if avg_pnl_cash is not None:
                avg_trade_return = float(avg_pnl_cash) / float(initial_cash)
            logger.info({"event": "trade_analyzer_dump", "analysis": ta})
        except Exception as e:
            logger.warning({"event": "trade_analyzer_parse_error", "error": str(e)})

        total_return = portfolio_value / initial_cash - 1.0

        # ---- drawdown pela curva de equity (fração positiva 0..1) ----
        eq = [r["equity"] for r in strat.analyzers.equity_logger.records]
        dds: List[float] = []
        peak = -float("inf")
        for v in eq:
            peak = max(peak, v)
            dd = 0.0 if peak <= 0 else (peak - v) / peak  # 0 no pico, >0 quando cai
            dds.append(dd)

        if dds:
            max_dd_from_curve = max(dds)  # maior queda relativa
            if max_dd is None or max_dd_from_curve > max_dd:
                max_dd = max_dd_from_curve

        # ---- salva curva diária com drawdown calculado ----
        recs = strat.analyzers.equity_logger.records
        for i, rec in enumerate(recs):
            dd_val = float(dds[i]) if i < len(dds) else 0.0
            db.add(DailyPosition(
                backtest_id=bt_row.id,
                date=rec["date"],
                position_size=rec["position_size"],
                cash=rec["cash"],
                equity=rec["equity"],
                drawdown=dd_val,
            ))

        # ---- salva trades (2 linhas por trade: BUY e SELL) ----
        for t in strat.analyzers.trade_logger.trades:
            entry_dt = t["entry_dt"]
            exit_dt = t["exit_dt"]
            entry_price = float(t["entry_price"])
            exit_price = float(t["exit_price"])
            pnl = float(t["pnl"])
            size = float(abs(t["size"]) or 0.0)

            # inferir size se ainda 0
            if size == 0.0 and exit_price != entry_price:
                try:
                    size = abs(pnl) / abs(exit_price - entry_price)
                except Exception:
                    size = 0.0

            db.add(Trade(
                backtest_id=bt_row.id,
                date=entry_dt.date(),
                side="BUY",
                price=entry_price,
                size=size,
                commission=None,
                pnl=None,
            ))
            db.add(Trade(
                backtest_id=bt_row.id,
                date=exit_dt.date(),
                side="SELL",
                price=exit_price,
                size=-size,
                commission=None,
                pnl=pnl,
            ))

        db.add(Metric(
            backtest_id=bt_row.id,
            total_return=total_return,
            sharpe=sharpe,
            max_drawdown=max_dd,
            win_rate=win_rate,
            avg_trade_return=avg_trade_return,
        ))

        bt_row.status = "finished"
        db.commit()
        logger.info({"event": "backtest_end", "id": bt_row.id, "portfolio_value": portfolio_value})

    except Exception as e:
        logger.error({"event": "backtest_error", "id": backtest_id, "error": str(e)})
        try:
            bt_row = db.query(Backtest).filter(Backtest.id == backtest_id).first()
            if bt_row:
                bt_row.status = "failed"
                db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()

def run_backtest(backtest_id: int) -> None:
    return run_backtest_task(backtest_id)

__all__ = ["run_backtest_task", "run_backtest"]
