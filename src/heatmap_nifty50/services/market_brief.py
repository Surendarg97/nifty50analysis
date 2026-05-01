from __future__ import annotations

import gzip
import io
import json
from datetime import datetime, timezone
from typing import Any, Dict

import numpy as np
import pandas as pd
import requests
import streamlit as st

from heatmap_nifty50.config import INSTRUMENT_MASTER_URL, NIFTY50_INDEX_KEY
from heatmap_nifty50.interfaces import ICandleClient, IMarketBriefService
from heatmap_nifty50.models import MarketInstrument



class MarketBriefService(IMarketBriefService):
    def __init__(self, candle_client: ICandleClient) -> None:
        self.candle_client = candle_client

    def build_market_brief(self, access_token: str) -> Dict[str, Any]:
        if not access_token:
            raise ValueError("Upstox access token is required.")

        instruments = get_market_instruments()
        spot = instruments["spot"]
        future = instruments.get("future")

        spot_15m, _ = self.candle_client.get_candles(spot.instrument_key, "15m")
        spot_1d, _ = self.candle_client.get_candles(spot.instrument_key, "1D")
        spot_1w, _ = self.candle_client.get_candles(spot.instrument_key, "1W")

        if spot_15m.empty or spot_1d.empty or spot_1w.empty:
            raise RuntimeError("Not enough candle data returned for NIFTY 50 market brief.")

        latest_price = float(spot_15m["close"].iloc[-1])
        latest_15m = spot_15m.copy()
        latest_15m["ema_9"] = latest_15m["close"].ewm(span=9, adjust=False).mean()
        latest_15m["ema_21"] = latest_15m["close"].ewm(span=21, adjust=False).mean()

        daily = spot_1d.copy()
        daily["ema_20"] = daily["close"].ewm(span=20, adjust=False).mean()
        daily["ema_50"] = daily["close"].ewm(span=50, adjust=False).mean()

        intraday_levels = _pivot_levels(spot_1d)
        swing_levels = _pivot_levels(spot_1w)

        intraday_bias = _trend_label(
            latest_price,
            float(latest_15m["ema_9"].iloc[-1]),
            float(latest_15m["ema_21"].iloc[-1]),
        )
        swing_bias = _trend_label(
            latest_price,
            float(daily["ema_20"].iloc[-1]),
            float(daily["ema_50"].iloc[-1]),
        )

        recent_range = float(spot_1d["high"].iloc[-1] - spot_1d["low"].iloc[-1])
        weekly_high = float(spot_1w["high"].tail(8).max())
        weekly_low = float(spot_1w["low"].tail(8).min())

        result: Dict[str, Any] = {
            "spot": {
                "instrument": spot,
                "price": latest_price,
                "change_pct": float(
                    ((latest_price - float(spot_1d["close"].iloc[-2])) / float(spot_1d["close"].iloc[-2])) * 100.0
                ) if len(spot_1d) >= 2 else 0.0,
            },
            "intraday": {
                "bias": intraday_bias,
                "pivot": intraday_levels["pivot"],
                "support_1": intraday_levels["support_1"],
                "support_2": intraday_levels["support_2"],
                "resistance_1": intraday_levels["resistance_1"],
                "resistance_2": intraday_levels["resistance_2"],
                "day_range": recent_range,
            },
            "swing": {
                "bias": swing_bias,
                "weekly_high": weekly_high,
                "weekly_low": weekly_low,
                "pivot": swing_levels["pivot"],
                "support_1": swing_levels["support_1"],
                "resistance_1": swing_levels["resistance_1"],
            },
            "factors": [
                f"Price vs intraday pivot: {_distance_text(latest_price, intraday_levels['pivot'])}",
                f"Distance to R1: {_distance_text(intraday_levels['resistance_1'], latest_price)}",
                f"Distance to S1: {_distance_text(latest_price, intraday_levels['support_1'])}",
                f"8-week range: {weekly_low:,.2f} to {weekly_high:,.2f}",
            ],
        }

        if future is not None:
            future_15m, _ = self.candle_client.get_candles(future.instrument_key, "15m")
            if not future_15m.empty:
                future_price = float(future_15m["close"].iloc[-1])
                result["future"] = {
                    "instrument": future,
                    "price": future_price,
                    "spread": future_price - latest_price,
                }

        return result


def _resolve_nearest_nifty_future() -> MarketInstrument | None:
    response = requests.get(INSTRUMENT_MASTER_URL, timeout=20)
    response.raise_for_status()
    with gzip.GzipFile(fileobj=io.BytesIO(response.content)) as stream:
        rows = pd.DataFrame(json.load(stream))

    if rows.empty:
        return None

    rows = rows[
        (rows["segment"] == "NSE_FO")
        & (rows["instrument_type"] == "FUT")
        & (rows["asset_symbol"] == "NIFTY")
        & (rows["underlying_key"] == NIFTY50_INDEX_KEY)
    ].copy()
    if rows.empty:
        return None

    rows["expiry"] = pd.to_numeric(rows["expiry"], errors="coerce")
    rows = rows[rows["expiry"] >= int(datetime.now(timezone.utc).timestamp() * 1000)]
    if rows.empty:
        return None

    nearest = rows.sort_values("expiry").iloc[0]
    expiry_text = datetime.fromtimestamp(float(nearest["expiry"]) / 1000, tz=timezone.utc).isoformat(timespec="seconds")
    return MarketInstrument(
        label="NIFTY Future",
        instrument_key=str(nearest["instrument_key"]),
        trading_symbol=str(nearest["trading_symbol"]),
        expiry=expiry_text,
    )


@st.cache_data(ttl=300, show_spinner=False)
def get_market_instruments() -> Dict[str, MarketInstrument]:
    instruments = {
        "spot": MarketInstrument(
            label="NIFTY 50 Spot",
            instrument_key=NIFTY50_INDEX_KEY,
            trading_symbol="NIFTY 50",
        )
    }
    future = _resolve_nearest_nifty_future()
    if future is not None:
        instruments["future"] = future
    return instruments


def _pivot_levels(frame: pd.DataFrame) -> Dict[str, float]:
    previous = frame.iloc[-2] if len(frame) >= 2 else frame.iloc[-1]
    high = float(previous["high"])
    low = float(previous["low"])
    close = float(previous["close"])
    pivot = (high + low + close) / 3.0
    return {
        "pivot": pivot,
        "support_1": (2 * pivot) - high,
        "support_2": pivot - (high - low),
        "resistance_1": (2 * pivot) - low,
        "resistance_2": pivot + (high - low),
        "prev_high": high,
        "prev_low": low,
        "prev_close": close,
    }


def _trend_label(price: float, fast: float, slow: float) -> str:
    if price > fast > slow:
        return "Bullish"
    if price < fast < slow:
        return "Bearish"
    return "Neutral"


def _distance_text(current: float, level: float) -> str:
    return f"{current - level:+.2f}"


@st.cache_data(ttl=60, show_spinner=False)
def build_market_brief(access_token: str) -> Dict[str, Any]:
    from heatmap_nifty50.services.candles import UpstoxCandleClient
    service = MarketBriefService(UpstoxCandleClient(access_token))
    return service.build_market_brief(access_token)
