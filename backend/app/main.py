from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.db import get_db_connection
from app.routers import auth, channels, ws

app = FastAPI(title="VPC Chat App")
app.include_router(auth.router)
app.include_router(ws.router)
app.include_router(channels.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    return {"status": "ok", "db": "connected"}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
