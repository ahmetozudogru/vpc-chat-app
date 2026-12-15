import os
from fastapi import FastAPI, HTTPException
import psycopg

app = FastAPI(title="VPC Chat App")


@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/health/db")
def health_db():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=500, detail="DATABASE_URL is not set")
    try:
        with psycopg.connect(database_url, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        return {"status": "ok", "db": "connected"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database error: {exc}") from exc
