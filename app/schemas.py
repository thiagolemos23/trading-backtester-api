from __future__ import annotations
from datetime import date
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

# ------- IN -------
class BacktestRunIn(BaseModel):
    ticker: str
    start_date: date
    end_date: date
    strategy_type: str
    strategy_params: Optional[Dict[str, Any]] = Field(default_factory=dict)
    initial_cash: Optional[float] = 100000.0
    commission: Optional[float] = None

class UpdateIndicatorsIn(BaseModel):
    ticker: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None

# ------- OUT -------
class MetricsOut(BaseModel):
    total_return: Optional[float] = None
    sharpe: Optional[float] = None
    max_drawdown: Optional[float] = None
    win_rate: Optional[float] = None
    avg_trade_return: Optional[float] = None

class TradeOut(BaseModel):
    # passe ISO-8601 aqui
    date: Optional[str] = None
    side: Optional[str] = None
    price: Optional[float] = None
    size: Optional[float] = None
    commission: Optional[float] = None
    pnl: Optional[float] = None

class DailyPositionOut(BaseModel):
    date: date
    position_size: float
    cash: float
    equity: float
    drawdown: float

class BacktestResultOut(BaseModel):
    backtest_id: int
    metrics: MetricsOut
    trades: List[TradeOut]
    daily_positions: List[DailyPositionOut]
    equity_curve: List[DailyPositionOut]
