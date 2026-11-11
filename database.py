"""Backward-compatible facade for database layer."""

from storage.flight_database import FlightDatabase
from storage.models import (
    TELEMETRY_DB_RETENTION_DAYS,
    TELEMETRY_JSONL_MAX_BYTES,
    TELEMETRY_JSONL_MAX_FILES,
    FavoriteItem,
    PriceAlert,
    PriceHistoryItem,
)

__all__ = [
    "FavoriteItem",
    "PriceHistoryItem",
    "PriceAlert",
    "TELEMETRY_DB_RETENTION_DAYS",
    "TELEMETRY_JSONL_MAX_BYTES",
    "TELEMETRY_JSONL_MAX_FILES",
    "FlightDatabase",
]
