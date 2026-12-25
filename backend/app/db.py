import logging
import os

import psycopg
from fastapi import HTTPException, status


logger = logging.getLogger(__name__)

def get_db_connection():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="DATABASE_URL is not set",
        )
    try:
        return psycopg.connect(database_url, connect_timeout=3)
    except Exception as exc:
        logger.exception("Database connection failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc
