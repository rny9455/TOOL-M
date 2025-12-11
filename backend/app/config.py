# backend/app/config.py

import os

# Use PostgreSQL by default (SQLite only for development without Postgres)
USE_SQLITE = os.getenv("USE_SQLITE", "false").lower() == "true"

if USE_SQLITE:
    # SQLite for development/testing
    DATABASE_URL = "sqlite+aiosqlite:///./nms_dev.db"
else:
    # PostgreSQL connection for production
    DB_USER = os.getenv("DB_USER", "postgres")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_NAME = os.getenv("DB_NAME", "nmsdb")
    DATABASE_URL = f"postgresql+asyncpg://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# SNMP default community
SNMP_DEFAULT_COMMUNITY = "public"

# Polling interval in seconds
POLL_INTERVAL = 1
