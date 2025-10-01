# app/routers/backtests.py
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from sqlalchemy.orm import Session
from typing import Optional
from ..database import get_db
from ..models import Backtest, Metric, Trade, DailyPosition
from ..schemas import BacktestRunIn, BacktestResultOut, MetricsOut, TradeOut, DailyPositionOut
from ..services.backtest_engine import run_backtest_task as run_backtest

router = APIRouter(prefix="/backtests", tags=["backtests"])

@router.post("/run")
def run(payload: BacktestRunIn, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    bt = Backtest(
        ticker=payload.ticker.upper(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        strategy_type=payload.strategy_type,
        strategy_params_json=payload.strategy_params or {},
        initial_cash=payload.initial_cash,
        commission=payload.commission,
        status="queued",
    )
    db.add(bt)
    db.commit()
    db.refresh(bt)

    background_tasks.add_task(run_backtest, bt.id)
    return {"backtest_id": bt.id, "status": bt.status}


@router.get("/{id}/results", response_model=BacktestResultOut)
def results(id: int, db: Session = Depends(get_db)):
    bt = db.query(Backtest).filter(Backtest.id == id).first()
    if not bt:
        raise HTTPException(status_code=404, detail="Backtest not found")

    metric = db.query(Metric).filter(Metric.backtest_id == id).first()
    trades = (
        db.query(Trade)
        .filter(Trade.backtest_id == id)
        .order_by(Trade.id.asc())
        .all()
    )
    dps = (
        db.query(DailyPosition)
        .filter(DailyPosition.backtest_id == id)
        .order_by(DailyPosition.date.asc())
        .all()
    )

    def _iso(d):
        # aceita date/datetime/str/None e devolve ISO ou None
        if d is None:
            return None
        if hasattr(d, "isoformat"):
            return d.isoformat()
        return str(d)

    return BacktestResultOut(
        backtest_id=id,
        metrics=MetricsOut(
            total_return=metric.total_return if metric else None,
            sharpe=metric.sharpe if metric else None,
            max_drawdown=metric.max_drawdown if metric else None,
            win_rate=metric.win_rate if metric else None,
            avg_trade_return=metric.avg_trade_return if metric else None,
        ),
        trades=[
            TradeOut(
                date=_iso(t.date),
                side=t.side,
                price=t.price,
                size=t.size,
                commission=t.commission,
                pnl=t.pnl,
            )
            for t in trades
        ],
        daily_positions=[
            DailyPositionOut(
                date=d.date,
                position_size=d.position_size,
                cash=d.cash,
                equity=d.equity,
                drawdown=d.drawdown,
            )
            for d in dps
        ],
        equity_curve=[
            DailyPositionOut(
                date=d.date,
                position_size=d.position_size,
                cash=d.cash,
                equity=d.equity,
                drawdown=d.drawdown,
            )
            for d in dps
        ],
    )


@router.get("")
def list_backtests(
    skip: int = 0,
    limit: int = 50,
    ticker: Optional[str] = Query(default=None),
    strategy_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Backtest)
    if ticker:
        q = q.filter(Backtest.ticker == ticker.upper())
    if strategy_type:
        q = q.filter(Backtest.strategy_type == strategy_type)
    q = q.order_by(Backtest.created_at.desc()).offset(skip).limit(limit)
    rows = q.all()
    return [
        {
            "id": r.id,
            "ticker": r.ticker,
            "strategy_type": r.strategy_type,
            "created_at": r.created_at.isoformat(),
            "status": r.status,
        }
        for r in rows
    ]
