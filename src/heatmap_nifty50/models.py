from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Timeframe:
    label: str
    unit: str
    interval: int
    lookback_days: int


@dataclass
class EngineStatus:
    running: bool
    connected: bool
    subscribed_count: int
    last_tick_at: Optional[str]
    last_error: Optional[str]
    next_retry_at: Optional[str]
    reconnect_attempts: int


@dataclass(frozen=True)
class MarketInstrument:
    label: str
    instrument_key: str
    trading_symbol: str
    expiry: Optional[str] = None
