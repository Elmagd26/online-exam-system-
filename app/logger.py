"""
Structured Logging — loguru
Log levels: DEBUG / INFO / WARNING / ERROR / CRITICAL
Captures: API requests, auth events, CRUD ops, errors
"""
import sys
from loguru import logger

# Remove default handler
logger.remove()

# ── Console handler (colored, human-readable) ─────────────────────────────────
logger.add(
    sys.stdout,
    level="DEBUG",
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> — <level>{message}</level>",
    colorize=True,
)

# ── File handler — all logs (JSON-style for monitoring) ───────────────────────
logger.add(
    "logs/app.log",
    level="DEBUG",
    rotation="10 MB",
    retention="7 days",
    compression="zip",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
    enqueue=True,
)

# ── File handler — errors only ────────────────────────────────────────────────
logger.add(
    "logs/errors.log",
    level="ERROR",
    rotation="5 MB",
    retention="14 days",
    compression="zip",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
    enqueue=True,
)

# ── File handler — auth events specifically ───────────────────────────────────
logger.add(
    "logs/auth.log",
    level="INFO",
    rotation="5 MB",
    retention="14 days",
    filter=lambda record: "AUTH" in record["message"],
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
    enqueue=True,
)

import os
os.makedirs("logs", exist_ok=True)
