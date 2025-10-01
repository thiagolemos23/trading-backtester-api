from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import date
import yfinance as yf
import pandas as pd
import numpy as np

from ..database import get_db
from ..models import Symbol, Price, Indicator
from ..schemas import UpdateIndicatorsIn

router = APIRouter(prefix="/data", tags=["data"])

# -----------------------------
# Helper: baixa preços com fallback (Yahoo -> Stooq)
# -----------------------------
def fetch_prices_with_fallback(ticker: str, start: date, end: date | None) -> pd.DataFrame:
    # 1) Tenta Yahoo Finance
    try:
        df = yf.download(ticker, start=start, end=end, progress=False, threads=False)
        if df is not None and not df.empty:
            # Index do yfinance é DatetimeIndex; ao resetar vira coluna "Date"
            df = df[["Open", "High", "Low", "Close", "Volume"]].rename(columns=str.lower).copy()
            df.reset_index(inplace=True)  # cria coluna "Date"
            # garante tipo date (sem hora/tz)
            df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.date
            df = df.dropna(subset=["Date"])
            return df
    except Exception:
        pass

    # 2) Fallback: Stooq (CSV)
    sym = ticker.lower()
    if sym.endswith(".sa") or sym.endswith(".us"):
        stq = sym
    else:
        stq = f"{sym}.us"

    url = f"https://stooq.com/q/d/l/?s={stq}&i=d"
    try:
        df = pd.read_csv(url)
        if df is not None and not df.empty:
            df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.date
            df = df.dropna(subset=["Date"])
            if start:
                df = df[df["Date"] >= start]
            if end:
                df = df[df["Date"] <= end]
            df = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
            # normaliza para minúsculas e garante tipos numéricos
            for c in ["open", "high", "low", "close", "volume"]:
                if c in df.columns:
                    df[c] = pd.to_numeric(df[c], errors="coerce")
            df = df.dropna(subset=["open", "high", "low", "close"])
            return df
    except Exception:
        pass

    return pd.DataFrame()

@router.post("/prices/sync")
def sync_prices(payload: UpdateIndicatorsIn, db: Session = Depends(get_db)):
    ticker = payload.ticker.upper().strip()
    if not ticker:
        raise HTTPException(status_code=400, detail="ticker é obrigatório")

    sym = db.query(Symbol).filter(Symbol.ticker == ticker).first()
    if not sym:
        sym = Symbol(ticker=ticker)
        db.add(sym)
        db.commit()
        db.refresh(sym)

    start = payload.start_date or date(2000, 1, 1)
    end = payload.end_date  # pode ser None (até hoje)

    df = fetch_prices_with_fallback(ticker, start, end)
    if df.empty:
        raise HTTPException(status_code=400, detail="Sem dados do Yahoo/Stooq para este ticker/período")

    inserted = 0
    for _, row in df.iterrows():
        dt = row["Date"]
        if pd.isna(dt):
            continue
        try:
            p = Price(
                symbol_id=sym.id,
                date=dt,
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row.get("volume", 0.0)) if row.get("volume", None) is not None else 0.0,
            )
            db.add(p)
            db.commit()
            inserted += 1
        except Exception:
            db.rollback()  # duplicado etc.
    return {"ticker": ticker, "rows_inserted": inserted}

@router.post("/indicators/compute")
def compute_indicators(payload: UpdateIndicatorsIn, db: Session = Depends(get_db)):
    ticker = payload.ticker.upper().strip()
    if not ticker:
        raise HTTPException(status_code=400, detail="ticker é obrigatório")
    sym = db.query(Symbol).filter(Symbol.ticker == ticker).first()
    if not sym:
        raise HTTPException(status_code=404, detail="Ticker não encontrado. Rode /data/prices/sync antes.")

    q = db.query(Price).filter(Price.symbol_id == sym.id)
    if payload.start_date:
        q = q.filter(Price.date >= payload.start_date)
    if payload.end_date:
        q = q.filter(Price.date <= payload.end_date)
    rows = q.order_by(Price.date.asc()).all()
    if not rows:
        raise HTTPException(status_code=400, detail="Sem dados de preço para calcular indicadores")

    df = pd.DataFrame([
        dict(date=r.date, open=r.open, high=r.high, low=r.low, close=r.close, volume=r.volume)
        for r in rows
    ])
    df.set_index("date", inplace=True)

    # Indicadores básicos
    df["sma_fast"] = df["close"].rolling(50, min_periods=50).mean()
    df["sma_slow"] = df["close"].rolling(200, min_periods=200).mean()
    df["donchian_high"] = df["high"].rolling(20, min_periods=20).max()
    df["donchian_low"] = df["low"].rolling(10, min_periods=10).min()
    df["mom_60"] = df["close"].pct_change(60)

    # ATR(14) manual
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["close"].astype(float)
    prev_close = close.shift(1)

    tr = np.maximum.reduce([
        (high - low).values,
        (high - prev_close).abs().values,
        (low - prev_close).abs().values,
    ])
    df["atr_14"] = pd.Series(tr, index=df.index).rolling(14, min_periods=14).mean()

    inserted = 0
    cols = ["sma_fast", "sma_slow", "donchian_high", "donchian_low", "mom_60", "atr_14"]
    for idx, row in df.iterrows():
        for name in cols:
            val = row.get(name)
            if pd.notna(val):
                ind = Indicator(
                    symbol_id=sym.id,
                    date=idx,
                    name=name,
                    value=float(val),
                    params_hash="default",
                )
                try:
                    db.add(ind); db.commit(); inserted += 1
                except Exception:
                    db.rollback()
    return {"ticker": ticker, "indicators_inserted": inserted}

@router.post("/indicators/update")
def update_indicators(payload: UpdateIndicatorsIn, db: Session = Depends(get_db)):
    sync_res = sync_prices(payload, db)
    comp_res = compute_indicators(payload, db)
    return {
        "ticker": payload.ticker.upper().strip(),
        "prices_rows_inserted": sync_res.get("rows_inserted", 0),
        "indicators_inserted": comp_res.get("indicators_inserted", 0),
    }
