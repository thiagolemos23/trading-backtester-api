from sqlalchemy import Column, Integer, String, DateTime, Float, Date, ForeignKey, UniqueConstraint, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from .database import Base

class Symbol(Base):
    __tablename__ = "symbols"
    id = Column(Integer, primary_key=True)
    ticker = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=True)
    exchange = Column(String, nullable=True)
    currency = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Price(Base):
    __tablename__ = "prices"
    id = Column(Integer, primary_key=True)
    symbol_id = Column(Integer, ForeignKey("symbols.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, nullable=True)
    __table_args__ = (UniqueConstraint("symbol_id", "date", name="uix_prices_symbol_date"),)
    symbol = relationship("Symbol", lazy="joined")

class Indicator(Base):
    __tablename__ = "indicators"
    id = Column(Integer, primary_key=True)
    symbol_id = Column(Integer, ForeignKey("symbols.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    name = Column(String, nullable=False, index=True)
    value = Column(Float, nullable=False)
    params_hash = Column(String, nullable=False, default="default")
    __table_args__ = (UniqueConstraint("symbol_id", "date", "name", "params_hash", name="uix_ind_symbol_date_name_params"),)
    symbol = relationship("Symbol", lazy="joined")

class Backtest(Base):
    __tablename__ = "backtests"
    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    ticker = Column(String, nullable=False, index=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    strategy_type = Column(String, nullable=False)
    strategy_params_json = Column(JSON, nullable=True)
    initial_cash = Column(Float, nullable=False, default=100000.0)
    commission = Column(Float, nullable=True)
    status = Column(String, nullable=False, default="queued")

class Trade(Base):
    __tablename__ = "trades"
    id = Column(Integer, primary_key=True)
    backtest_id = Column(Integer, ForeignKey("backtests.id"), index=True)
    # LEGADO: duas linhas por round-trip (BUY de entrada, SELL de saída)
    date = Column(Date, nullable=False)
    side = Column(String, nullable=False)  # BUY / SELL
    price = Column(Float, nullable=False)
    size = Column(Float, nullable=False)   # positiva no BUY, negativa no SELL
    commission = Column(Float, nullable=True)
    pnl = Column(Float, nullable=True)     # pnl só preenchido na linha SELL (fechamento)

class DailyPosition(Base):
    __tablename__ = "daily_positions"
    id = Column(Integer, primary_key=True)
    backtest_id = Column(Integer, ForeignKey("backtests.id"), index=True)
    date = Column(Date, nullable=False)
    position_size = Column(Float, nullable=False)
    cash = Column(Float, nullable=False)
    equity = Column(Float, nullable=False)
    drawdown = Column(Float, nullable=False)

class Metric(Base):
    __tablename__ = "metrics"
    id = Column(Integer, primary_key=True)
    backtest_id = Column(Integer, ForeignKey("backtests.id"), index=True)
    total_return = Column(Float, nullable=True)
    sharpe = Column(Float, nullable=True)
    max_drawdown = Column(Float, nullable=True)
    win_rate = Column(Float, nullable=True)
    avg_trade_return = Column(Float, nullable=True)

class JobRun(Base):
    __tablename__ = "job_runs"
    id = Column(Integer, primary_key=True)
    job_name = Column(String, index=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime, nullable=True)
    status = Column(String, default="started")
    message = Column(String, nullable=True)
