from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, Tuple
from urllib.parse import quote

import pandas as pd
import requests


HISTORICAL_CANDLE_URL = "https://api.upstox.com/v3/historical-candle"


@dataclass(frozen=True)
class Timeframe:
    label: str
    unit: str
    interval: int
    lookback_days: int


TIMEFRAMES: Dict[str, Timeframe] = {
    "5m": Timeframe("5m", "minutes", 5, 7),
    "15m": Timeframe("15m", "minutes", 15, 20),
    "1h": Timeframe("1h", "hours", 1, 60),
    "4h": Timeframe("4h", "hours", 4, 90),
    "1D": Timeframe("1D", "days", 1, 365),
    "1W": Timeframe("1W", "weeks", 1, 365 * 3),
}


class UpstoxCandleClient:
    def __init__(self, access_token: str, timeout: int = 20) -> None:
        self.access_token = access_token
        self.timeout = timeout

    def get_candles(self, instrument_key: str, timeframe_key: str) -> Tuple[pd.DataFrame, Timeframe]:
        if timeframe_key not in TIMEFRAMES:
            raise ValueError(f"Unsupported timeframe: {timeframe_key}")
        if not instrument_key:
            raise ValueError("Instrument key is required for candle lookup.")

        timeframe = TIMEFRAMES[timeframe_key]
        to_date = date.today()
        from_date = to_date - timedelta(days=timeframe.lookback_days)
        encoded_key = quote(instrument_key, safe="")
        url = (
            f"{HISTORICAL_CANDLE_URL}/{encoded_key}/"
            f"{timeframe.unit}/{timeframe.interval}/{to_date:%Y-%m-%d}/{from_date:%Y-%m-%d}"
        )
        response = requests.get(
            url,
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {self.access_token}",
            },
            timeout=self.timeout,
        )
        if response.status_code != 200:
            raise RuntimeError(
                f"Candle API failed: HTTP {response.status_code} {response.reason}: "
                f"{response.text[:500]}"
            )

        payload = response.json()
        candles = payload.get("data", {}).get("candles", [])
        frame = self._candles_to_frame(candles)
        return frame, timeframe

    @staticmethod
    def _candles_to_frame(candles: list[list[object]]) -> pd.DataFrame:
        columns = ["timestamp", "open", "high", "low", "close", "volume", "open_interest"]
        frame = pd.DataFrame(candles, columns=columns[: len(candles[0])] if candles else columns)
        if frame.empty:
            return pd.DataFrame(columns=columns)

        for column in columns:
            if column not in frame.columns:
                frame[column] = 0

        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
        for column in ["open", "high", "low", "close", "volume", "open_interest"]:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")

        return (
            frame.dropna(subset=["timestamp", "open", "high", "low", "close"])
            .sort_values("timestamp")
            .reset_index(drop=True)
        )
