from fastapi import FastAPI
from .routers import health, data, backtests

tags_metadata = [
    {"name": "health", "description": "Status do serviço"},
    {"name": "data", "description": "Atualização de dados e indicadores"},
    {"name": "backtests", "description": "Execução e resultados de backtests"},
]

app = FastAPI(title="Trading Backtests API", openapi_tags=tags_metadata)

app.include_router(health.router)
app.include_router(data.router)
app.include_router(backtests.router)
