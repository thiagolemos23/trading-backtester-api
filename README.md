# Trading Algorítmico API (FastAPI + Backtrader + Postgres + Docker)
API para executar backtests de estratégias (ex.: SMA Cross) usando Backtrader.
Resultados (métricas, trades e curva de equity) são persistidos em PostgreSQL e expostos por endpoi---
## ■ Stack
- FastAPI (Uvicorn)
- SQLAlchemy + PostgreSQL
- Backtrader
- Docker / Docker Compose
---
## ■ Como rodar
> Requisitos: Docker Desktop instalado e rodando.
1. **Subir os serviços**
```powershell
docker compose up --build
```
2. **Acessar a API no navegador**
■ http://localhost:8000/docs
Lá você pode testar todos os endpoints com interface Swagger.
---
## ■ Exemplos de uso via curl
### 1. Rodar um backtest
Crie um arquivo `body.json` com os parâmetros, exemplo:
```json
{
 "ticker": "AAPL",
 "start_date": "2020-01-01",
 "end_date": "2024-12-31",
 "strategy_type": "sma_cross",
 "strategy_params": { "fast": 50, "slow": 200 },
 "initial_cash": 100000,
 "commission": 0.001
}
```
Execute o backtest:
```powershell
curl.exe -X POST "http://localhost:8000/backtests/run" `
 -H "accept: application/json" `
 -H "Content-Type: application/json" `
 -d "@body.json"
```
**Resposta esperada:**
```json
{ "backtest_id": 42, "status": "queued" }
```
---
### 2. Consultar o resultado de um backtest
Troque `{ID}` pelo id retornado no passo anterior:
```powershell
curl.exe -X GET "http://localhost:8000/backtests/{ID}/results" -H "accept: application/json"
```
**Resposta esperada:**
```json
{
 "backtest_id": 42,
 "metrics": {
 "total_return": 0.10,
 "sharpe": 1.23,
 "max_drawdown": -0.05,
 "win_rate": 0.55,
 "avg_trade_return": 0.003
 },
 "trades": [
 { "date": "2021-02-01", "side": "BUY", "price": 130.0, "size": 1.0, "pnl": null },
 { "date": "2021-02-15", "side": "SELL", "price": 140.0, "size": -1.0, "pnl": 10.0 }
 ],
 "equity_curve": [
 { "date": "2021-02-01", "equity": 100000.0, "cash": 99870.0, "position_size": 1.0, "drawdown":  { "date": "2021-02-15", "equity": 100010.0, "cash": 100010.0, "position_size": 0.0, "drawdown": ],
 "daily_positions": [...]
}
```
---
### 3. Listar backtests executados
```powershell
curl.exe -X GET "http://localhost:8000/backtests?skip=0&limit=50" -H "accept: application/json"
```
**Resposta esperada:**
```json
[
 { "id": 42, "ticker": "AAPL", "strategy_type": "sma_cross", "created_at": "2025-09-30T20:15:00",  { "id": 41, "ticker": "AAPL", "strategy_type": "momentum", "created_at": "2025-09-30T18:03:00", "]
```
---
## ■ Estrutura do projeto (resumida)
```
projeto/
■■■ app/
■ ■■■ routers/
■ ■ ■■■ backtests.py
■ ■■■ services/
■ ■ ■■■ backtest_engine.py
■ ■■■ models.py
■ ■■■ schemas.py
■ ■■■ database.py
■ ■■■ main.py
■
■■■ docker-compose.yml
■■■ Dockerfile
■■■ requirements.txt
■■■ README.md
```
---
## ■ Licença
Este projeto é apenas para fins educacionais e de avaliação técnica.
