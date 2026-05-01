import gzip
import io
import json
import logging
import os
import ssl
import threading
import time
import uuid
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

import numpy as np
import pandas as pd
import requests
import websocket
from google.protobuf import json_format
from upstox_client.feeder.proto import MarketDataFeedV3_pb2

from heatmap_nifty50.config import (
    AUTHORIZE_URL_V3,
    ENGINE_LOG_PATH,
    INSTRUMENT_MAP_PATH,
    LOG_DIR,
    NIFTY50_INDEX_KEY,
    WEIGHTS_PATH,
    WS_ORIGIN,
)
from heatmap_nifty50.interfaces import IEngine
from heatmap_nifty50.models import EngineStatus


def _build_logger() -> logging.Logger:
    LOG_DIR.mkdir(exist_ok=True)
    logger = logging.getLogger("nifty50.engine")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not any(isinstance(handler, RotatingFileHandler) for handler in logger.handlers):
        handler = RotatingFileHandler(
            ENGINE_LOG_PATH,
            maxBytes=2_000_000,
            backupCount=5,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(threadName)s %(message)s")
        )
        logger.addHandler(handler)
    return logger


LOGGER = _build_logger()


class UpstoxNiftyContributionEngine(IEngine):
    def __init__(
        self,
        access_token: Optional[str] = None,
        weights_path: str = str(WEIGHTS_PATH),
        instrument_map_path: str = str(INSTRUMENT_MAP_PATH),
        mode: str = "full",
        reconnect_interval: int = 30,
        max_reconnect_interval: int = 300,
        rate_limit_cooldown: int = 300,
    ) -> None:
        self.access_token = access_token or os.getenv("UPSTOX_ACCESS_TOKEN", "")
        self.weights_path = Path(weights_path)
        self.instrument_map_path = Path(instrument_map_path)
        self.mode = mode
        self.reconnect_interval = reconnect_interval
        self.max_reconnect_interval = max_reconnect_interval
        self.rate_limit_cooldown = rate_limit_cooldown

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._streamer: Any = None
        self._ws_app: Optional[websocket.WebSocketApp] = None
        self._connected = False
        self._last_error: Optional[str] = None
        self._last_tick_at: Optional[str] = None
        self._next_retry_at: Optional[str] = None
        self._reconnect_attempts = 0

        self.weights = self._load_weights(self.weights_path)
        self.instrument_map = self._load_instrument_map(self.instrument_map_path)
        self.symbol_to_instrument = {
            symbol: instrument_key
            for instrument_key, symbol in self.instrument_map.items()
            if symbol in set(self.weights["symbol"])
        }
        self.nifty_future = self._resolve_nearest_nifty_future()
        self.market_instruments = self._build_market_instruments()
        self.instrument_keys = self._build_subscription_keys()
        self._state = self._build_initial_state()
        self._market_state = self._build_market_state()
        LOGGER.info(
            "Engine initialized with %s weights, %s subscribed instruments, mode=%s, future=%s",
            len(self.weights),
            len(self.instrument_keys),
            self.mode,
            self.nifty_future.get("trading_symbol") if self.nifty_future else None,
        )

    def start(self) -> None:
        if not self.access_token:
            raise ValueError("UPSTOX_ACCESS_TOKEN is missing.")

        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_forever,
                name="upstox-nifty-contribution-engine",
                daemon=True,
            )
            self._thread.start()
            LOGGER.info("Engine thread started")

    def stop(self) -> None:
        LOGGER.info("Engine stop requested")
        self._stop_event.set()
        streamer = self._streamer
        if streamer is not None and hasattr(streamer, "disconnect"):
            try:
                streamer.disconnect()
            except Exception as exc:
                self._set_error(exc)
        if self._ws_app is not None:
            try:
                self._ws_app.close()
            except Exception as exc:
                self._set_error(exc)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        with self._lock:
            self._connected = False

    def get_status(self) -> EngineStatus:
        with self._lock:
            return EngineStatus(
                running=bool(self._thread and self._thread.is_alive()),
                connected=self._connected,
                subscribed_count=len(self.instrument_keys),
                last_tick_at=self._last_tick_at,
                last_error=self._last_error,
                next_retry_at=self._next_retry_at,
                reconnect_attempts=self._reconnect_attempts,
            )

    def get_dataframe(self) -> pd.DataFrame:
        with self._lock:
            records = [dict(row) for row in self._state.values()]

        df = pd.DataFrame.from_records(records)
        if df.empty:
            return self._empty_dataframe()

        numeric_columns = [
            "weight",
            "ltp",
            "prev_close",
            "change_pct",
            "contribution",
            "previous_contribution",
            "contribution_delta",
        ]
        for column in numeric_columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")
        return df.sort_values("contribution", ascending=False, na_position="last")

    def get_total_contribution(self) -> float:
        df = self.get_dataframe()
        if df.empty:
            return 0.0
        return float(df["contribution"].fillna(0.0).sum())

    def get_sector_summary(self) -> pd.DataFrame:
        df = self.get_dataframe()
        if df.empty:
            return pd.DataFrame(
                columns=["sector", "weight", "change_pct", "contribution", "contribution_delta", "active"]
            )

        active = df["ltp"].notna()
        grouped = (
            df.assign(active=active.astype(int))
            .groupby("sector", as_index=False)
            .agg(
                weight=("weight", "sum"),
                change_pct=("change_pct", "mean"),
                contribution=("contribution", "sum"),
                contribution_delta=("contribution_delta", "sum"),
                active=("active", "sum"),
            )
            .sort_values("contribution", ascending=False)
        )
        return grouped

    def get_market_snapshot(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return {key: dict(value) for key, value in self._market_state.items()}

    def get_breadth_summary(self) -> Dict[str, int]:
        df = self.get_dataframe()
        if df.empty:
            return {"positive": 0, "negative": 0, "neutral": 0, "active": 0, "total": 0}

        active = df["ltp"].notna()
        positive = active & (df["change_pct"].fillna(0.0) > 0)
        negative = active & (df["change_pct"].fillna(0.0) < 0)
        neutral = active & ~(positive | negative)
        return {
            "positive": int(positive.sum()),
            "negative": int(negative.sum()),
            "neutral": int(neutral.sum()),
            "active": int(active.sum()),
            "total": int(len(df)),
        }

    def get_market_signal(self) -> str:
        df = self.get_dataframe()
        if df.empty:
            return "SIDEWAYS"

        top_weights = df.sort_values("weight", ascending=False).head(5)
        positive_and_rising = (
            (top_weights["contribution"].fillna(0.0) > 0)
            & (top_weights["contribution_delta"].fillna(0.0) > 0)
        )
        negative_top_weights = top_weights["contribution"].fillna(0.0) < 0

        if bool(positive_and_rising.all()):
            return "BULLISH"
        if int(negative_top_weights.sum()) >= 4:
            return "BEARISH"
        return "SIDEWAYS"

    def process_message(self, message: Any) -> None:
        payload = self._as_dict(message)
        feeds = self._extract_feeds(payload)
        if not feeds:
            LOGGER.debug("Ignored message without feeds")
            return

        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        updates = []
        for instrument_key, feed in feeds.items():
            instrument_key = str(instrument_key)
            market_symbol = self.market_instruments.get(instrument_key)
            if market_symbol:
                ltp, prev_close = self._extract_prices(feed)
                if ltp is not None:
                    updates.append((market_symbol, float(ltp), prev_close, now, "market"))
                continue

            symbol = self.instrument_map.get(instrument_key)
            if not symbol:
                continue

            ltp, prev_close = self._extract_prices(feed)
            if ltp is None:
                continue
            updates.append((symbol, float(ltp), prev_close, now, "stock"))

        if not updates:
            LOGGER.debug("Ignored feed update without usable symbols or prices")
            return

        with self._lock:
            for symbol, ltp, prev_close, updated_at, kind in updates:
                if kind == "market":
                    self._update_market_state(symbol, ltp, prev_close, updated_at)
                    continue

                current = self._state.get(symbol)
                if not current:
                    continue

                if prev_close is None or not np.isfinite(prev_close):
                    prev_close = current.get("prev_close")

                previous_contribution = float(current.get("contribution") or 0.0)
                change_pct = np.nan
                contribution = previous_contribution
                if prev_close and float(prev_close) > 0:
                    change_pct = (ltp - float(prev_close)) / float(prev_close) * 100.0
                    contribution = float(current["weight"]) * change_pct / 100.0

                current.update(
                    {
                        "ltp": ltp,
                        "prev_close": float(prev_close) if prev_close else np.nan,
                        "change_pct": change_pct,
                        "previous_contribution": previous_contribution,
                        "contribution": contribution,
                        "contribution_delta": contribution - previous_contribution,
                        "updated_at": updated_at,
                    }
                )

            self._last_tick_at = now
            self._last_error = None
        LOGGER.debug("Processed %s market updates", len(updates))

    def _run_forever(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._set_next_retry(None)
                self._connect_once()
            except Exception as exc:
                self._set_error(exc)
                self._set_connected(False)
                LOGGER.exception("Market data connection failed")

            if self._stop_event.is_set():
                break

            error_text = self._last_error or "websocket closed"
            if self._is_auth_error(error_text):
                LOGGER.error("Authentication/authorization error; stopping reconnect loop")
                self._stop_event.set()
                break
            if self._is_rate_limit_error(error_text):
                delay = self.rate_limit_cooldown
                retry_at = datetime.fromtimestamp(time.time() + delay, tz=timezone.utc).isoformat(timespec="seconds")
                self._set_next_retry(retry_at)
                LOGGER.error(
                    "Rate limited by Upstox; stopping automatic reconnect. Wait until %s before manual retry.",
                    retry_at,
                )
                self._stop_event.set()
                break

            delay = self._calculate_reconnect_delay(error_text)
            retry_at = datetime.fromtimestamp(time.time() + delay, tz=timezone.utc).isoformat(timespec="seconds")
            self._set_next_retry(retry_at)
            LOGGER.warning(
                "Websocket disconnected; retrying in %s seconds at %s. Last error: %s",
                delay,
                retry_at,
                error_text,
            )
            self._sleep_with_stop(delay)

    def _connect_once(self) -> None:
        websocket_url = self._get_authorized_websocket_url()
        closed_event = threading.Event()

        def on_open(ws: websocket.WebSocketApp) -> None:
            self._set_connected(True)
            self._reset_reconnect_backoff()
            self._set_next_retry(None)
            LOGGER.info("Upstox authorized websocket opened")
            request = {
                "guid": str(uuid.uuid4()),
                "method": "sub",
                "data": {
                    "mode": self.mode,
                    "instrumentKeys": self.instrument_keys,
                },
            }
            ws.send(json.dumps(request).encode("utf-8"), opcode=websocket.ABNF.OPCODE_BINARY)
            LOGGER.info("Subscribed to %s instruments using mode=%s", len(self.instrument_keys), self.mode)

        def on_message(_: websocket.WebSocketApp, message: bytes) -> None:
            try:
                decoded_data = MarketDataFeedV3_pb2.FeedResponse.FromString(message)
                payload = json_format.MessageToDict(decoded_data, preserving_proto_field_name=False)
                self.process_message(payload)
            except Exception as exc:
                self._set_error(exc)
                LOGGER.exception("Failed to process websocket message")

        def on_error(_: websocket.WebSocketApp, error: Any) -> None:
            self._set_error(error)
            LOGGER.error("Upstox websocket error: %s", error)
            if self._is_auth_error(str(error)) or self._is_rate_limit_error(str(error)):
                closed_event.set()

        def on_close(_: websocket.WebSocketApp, close_status_code: Any, close_msg: Any) -> None:
            self._set_connected(False)
            if close_status_code or close_msg:
                LOGGER.warning("Upstox websocket closed: code=%s msg=%s", close_status_code, close_msg)
            else:
                LOGGER.warning("Upstox websocket closed")
            closed_event.set()

        ws_app = websocket.WebSocketApp(
            websocket_url,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
            header=[
                f"Origin: {WS_ORIGIN}",
                "User-Agent: Python websocket-client",
                "Accept: application/json",
            ],
        )
        self._ws_app = ws_app
        LOGGER.info("Connecting to authorized Upstox websocket URL: %s", websocket_url)
        LOGGER.info("Using websocket Origin header: %s", WS_ORIGIN)
        ws_app.run_forever(
            sslopt={
                "cert_reqs": ssl.CERT_REQUIRED,
            },
            ping_interval=20,
            ping_timeout=10,
        )

        self._set_connected(False)
        closed_event.set()

    def _get_authorized_websocket_url(self) -> str:
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
            "User-Agent": "Python requests/urllib3",
            "Origin": WS_ORIGIN,
            "Content-Type": "application/json",
        }
        LOGGER.info("Requesting Upstox Market Data Feed Authorize V3 URL")
        LOGGER.debug("Authorize request headers: %s", {k: v for k, v in headers.items() if k != "Authorization"})
        response = requests.get(AUTHORIZE_URL_V3, headers=headers, timeout=15)
        if response.status_code != 200:
            body = response.text[:500]
            raise RuntimeError(
                f"Authorize V3 failed: HTTP {response.status_code} {response.reason}: {body}"
            )

        payload = response.json()
        url = (
            payload.get("data", {}).get("authorized_redirect_uri")
            or payload.get("data", {}).get("authorizedRedirectUri")
        )
        if not url:
            raise RuntimeError(f"Authorize V3 response did not include websocket URL: {payload}")

        LOGGER.info("Received authorized websocket URL")
        return str(url)

    def _build_market_instruments(self) -> Dict[str, str]:
        instruments = {NIFTY50_INDEX_KEY: "NIFTY50_INDEX"}
        if self.nifty_future and self.nifty_future.get("instrument_key"):
            instruments[str(self.nifty_future["instrument_key"])] = "NIFTY50_FUTURE"
        return instruments

    def _build_subscription_keys(self) -> list[str]:
        keys = list(self.instrument_map.keys()) + list(self.market_instruments.keys())
        seen = set()
        unique_keys = []
        for key in keys:
            if key not in seen:
                unique_keys.append(key)
                seen.add(key)
        return unique_keys

    def _build_market_state(self) -> Dict[str, Dict[str, Any]]:
        future_key = self.nifty_future.get("instrument_key") if self.nifty_future else ""
        future_symbol = self.nifty_future.get("trading_symbol") if self.nifty_future else "NIFTY FUTURE"
        future_expiry = self.nifty_future.get("expiry_iso") if self.nifty_future else None
        return {
            "NIFTY50_INDEX": {
                "symbol": "NIFTY50_INDEX",
                "label": "NIFTY 50",
                "instrument_key": NIFTY50_INDEX_KEY,
                "ltp": np.nan,
                "prev_close": np.nan,
                "change_pct": 0.0,
                "updated_at": None,
                "trading_symbol": "NIFTY 50",
                "expiry": None,
            },
            "NIFTY50_FUTURE": {
                "symbol": "NIFTY50_FUTURE",
                "label": "NIFTY FUT",
                "instrument_key": future_key or "",
                "ltp": np.nan,
                "prev_close": np.nan,
                "change_pct": 0.0,
                "updated_at": None,
                "trading_symbol": future_symbol,
                "expiry": future_expiry,
            },
        }

    def _update_market_state(
        self,
        symbol: str,
        ltp: float,
        prev_close: Optional[float],
        updated_at: str,
    ) -> None:
        current = self._market_state.get(symbol)
        if not current:
            return

        if prev_close is None or not np.isfinite(prev_close):
            prev_close = current.get("prev_close")

        change_pct = np.nan
        if prev_close and float(prev_close) > 0:
            change_pct = (ltp - float(prev_close)) / float(prev_close) * 100.0

        current.update(
            {
                "ltp": ltp,
                "prev_close": float(prev_close) if prev_close else np.nan,
                "change_pct": change_pct,
                "updated_at": updated_at,
            }
        )

    @staticmethod
    def _resolve_nearest_nifty_future() -> Dict[str, Any]:
        try:
            response = requests.get(INSTRUMENT_MASTER_URL, timeout=20)
            response.raise_for_status()
            with gzip.GzipFile(fileobj=io.BytesIO(response.content)) as stream:
                rows = json.load(stream)
        except Exception as exc:
            LOGGER.warning("Could not resolve nearest NIFTY future from instrument master: %s", exc)
            return {}

        now_ms = int(time.time() * 1000)
        futures = []
        for row in rows:
            if (
                row.get("segment") == "NSE_FO"
                and row.get("instrument_type") == "FUT"
                and row.get("asset_symbol") == "NIFTY"
                and row.get("underlying_key") == NIFTY50_INDEX_KEY
            ):
                expiry = int(row.get("expiry") or 0)
                if expiry >= now_ms:
                    futures.append(row)

        if not futures:
            LOGGER.warning("No active NIFTY future found in instrument master")
            return {}

        nearest = sorted(futures, key=lambda item: int(item.get("expiry") or 0))[0]
        expiry_ts = int(nearest.get("expiry") or 0) / 1000.0
        nearest["expiry_iso"] = datetime.fromtimestamp(expiry_ts, tz=timezone.utc).isoformat(timespec="seconds")
        LOGGER.info(
            "Resolved nearest NIFTY future: %s %s",
            nearest.get("trading_symbol"),
            nearest.get("instrument_key"),
        )
        return nearest

    def _build_initial_state(self) -> Dict[str, Dict[str, Any]]:
        state: Dict[str, Dict[str, Any]] = {}
        for row in self.weights.to_dict(orient="records"):
            symbol = str(row["symbol"]).upper()
            state[symbol] = {
                "symbol": symbol,
                "instrument_key": self.symbol_to_instrument.get(symbol, ""),
                "sector": row.get("sector", "OTHER"),
                "weight": float(row["weight"]),
                "ltp": np.nan,
                "prev_close": np.nan,
                "change_pct": 0.0,
                "previous_contribution": 0.0,
                "contribution": 0.0,
                "contribution_delta": 0.0,
                "updated_at": None,
            }
        return state

    @staticmethod
    def _load_weights(path: Path) -> pd.DataFrame:
        if not path.exists():
            raise FileNotFoundError(f"Missing weights file: {path}")

        df = pd.read_csv(path)
        required = {"symbol", "weight"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"Missing required columns in {path}: {sorted(missing)}")

        if "sector" not in df.columns:
            df["sector"] = "OTHER"

        df = df[["symbol", "weight", "sector"]].copy()
        df["symbol"] = df["symbol"].astype(str).str.upper().str.strip()
        df["sector"] = df["sector"].astype(str).str.upper().str.strip()
        df["weight"] = pd.to_numeric(df["weight"], errors="raise")
        df = df.drop_duplicates(subset=["symbol"], keep="last")
        return df.sort_values("weight", ascending=False).reset_index(drop=True)

    @staticmethod
    def _load_instrument_map(path: Path) -> Dict[str, str]:
        if not path.exists():
            raise FileNotFoundError(f"Missing instrument map file: {path}")

        with path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)

        if not isinstance(raw, dict):
            raise ValueError("instrument_map.json must be an object mapping instrument_key to symbol.")

        return {
            str(instrument_key).strip(): str(symbol).upper().strip()
            for instrument_key, symbol in raw.items()
        }

    @staticmethod
    def _empty_dataframe() -> pd.DataFrame:
        return pd.DataFrame(
            columns=[
                "symbol",
                "instrument_key",
                "sector",
                "weight",
                "ltp",
                "prev_close",
                "change_pct",
                "contribution",
                "previous_contribution",
                "contribution_delta",
                "updated_at",
            ]
        )

    @staticmethod
    def _as_dict(value: Any) -> Any:
        if value is None:
            return {}
        if isinstance(value, dict):
            return {key: UpstoxNiftyContributionEngine._as_dict(val) for key, val in value.items()}
        if isinstance(value, list):
            return [UpstoxNiftyContributionEngine._as_dict(item) for item in value]
        if isinstance(value, bytes):
            try:
                return json.loads(value.decode("utf-8"))
            except Exception:
                return {}
        if isinstance(value, str):
            try:
                return json.loads(value)
            except Exception:
                return {}
        if hasattr(value, "DESCRIPTOR"):
            try:
                from google.protobuf.json_format import MessageToDict

                return MessageToDict(value, preserving_proto_field_name=False)
            except Exception:
                return {}
        if hasattr(value, "to_dict"):
            try:
                return UpstoxNiftyContributionEngine._as_dict(value.to_dict())
            except Exception:
                return {}
        if hasattr(value, "__dict__"):
            return {
                key: UpstoxNiftyContributionEngine._as_dict(val)
                for key, val in vars(value).items()
                if not key.startswith("_")
            }
        return value

    @staticmethod
    def _extract_feeds(payload: Any) -> Dict[str, Any]:
        if not isinstance(payload, dict):
            return {}

        feeds = payload.get("feeds")
        if isinstance(feeds, dict):
            return feeds

        data = payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("feeds"), dict):
            return data["feeds"]

        return {}

    @classmethod
    def _extract_prices(cls, feed: Any) -> Tuple[Optional[float], Optional[float]]:
        feed = cls._as_dict(feed)
        ltp_paths = [
            ("fullFeed", "marketFF", "ltpc", "ltp"),
            ("full_feed", "market_ff", "ltpc", "ltp"),
            ("fullFeed", "indexFF", "ltpc", "ltp"),
            ("full_feed", "index_ff", "ltpc", "ltp"),
            ("marketFF", "ltpc", "ltp"),
            ("market_ff", "ltpc", "ltp"),
            ("ltpc", "ltp"),
        ]
        close_paths = [
            ("fullFeed", "marketFF", "ltpc", "cp"),
            ("full_feed", "market_ff", "ltpc", "cp"),
            ("fullFeed", "indexFF", "ltpc", "cp"),
            ("full_feed", "index_ff", "ltpc", "cp"),
            ("marketFF", "ltpc", "cp"),
            ("market_ff", "ltpc", "cp"),
            ("ltpc", "cp"),
            ("ltpc", "close"),
        ]

        ltp = cls._first_number(cls._first_path(feed, ltp_paths))
        prev_close = cls._first_number(cls._first_path(feed, close_paths))
        if prev_close is None:
            prev_close = cls._extract_daily_ohlc_close(feed)
        return ltp, prev_close

    @classmethod
    def _extract_daily_ohlc_close(cls, value: Any) -> Optional[float]:
        if isinstance(value, dict):
            ohlc = value.get("ohlc")
            if isinstance(ohlc, list):
                for candle in ohlc:
                    if not isinstance(candle, dict):
                        continue
                    interval = str(candle.get("interval", "")).lower()
                    if interval in {"1d", "d", "day"}:
                        close = cls._first_number(candle.get("close"))
                        if close is not None:
                            return close
            for child in value.values():
                close = cls._extract_daily_ohlc_close(child)
                if close is not None:
                    return close
        elif isinstance(value, list):
            for child in value:
                close = cls._extract_daily_ohlc_close(child)
                if close is not None:
                    return close
        return None

    @staticmethod
    def _first_path(payload: Any, paths: Iterable[Tuple[str, ...]]) -> Any:
        for path in paths:
            value = payload
            for part in path:
                if not isinstance(value, dict) or part not in value:
                    value = None
                    break
                value = value[part]
            if value is not None:
                return value
        return None

    @staticmethod
    def _first_number(value: Any) -> Optional[float]:
        if value is None or value == "":
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if not np.isfinite(number):
            return None
        return number

    def _set_connected(self, connected: bool) -> None:
        with self._lock:
            self._connected = connected

    def _set_error(self, error: Any) -> None:
        with self._lock:
            self._last_error = str(error)
        LOGGER.error("Engine error: %s", error)

    def _set_next_retry(self, value: Optional[str]) -> None:
        with self._lock:
            self._next_retry_at = value

    def _reset_reconnect_backoff(self) -> None:
        with self._lock:
            self._reconnect_attempts = 0

    def _calculate_reconnect_delay(self, error_text: str) -> int:
        with self._lock:
            self._reconnect_attempts += 1
            attempt = self._reconnect_attempts

        if self._is_rate_limit_error(error_text):
            return self.rate_limit_cooldown

        delay = self.reconnect_interval * (2 ** max(0, attempt - 1))
        return int(min(delay, self.max_reconnect_interval))

    @staticmethod
    def _is_rate_limit_error(error_text: str) -> bool:
        normalized = str(error_text).lower()
        return "429" in normalized or "too many requests" in normalized

    @staticmethod
    def _is_auth_error(error_text: str) -> bool:
        normalized = str(error_text).lower()
        return (
            "401" in normalized
            or "403" in normalized
            or "unauthorized" in normalized
            or "forbidden" in normalized
        )

    def _sleep_with_stop(self, seconds: int) -> None:
        end = time.time() + max(1, seconds)
        while not self._stop_event.is_set() and time.time() < end:
            time.sleep(0.25)


if __name__ == "__main__":
    engine = UpstoxNiftyContributionEngine()
    engine.start()
    try:
        while True:
            time.sleep(5)
            print(engine.get_dataframe().head(10).to_string(index=False))
            print(f"Total contribution: {engine.get_total_contribution():+.4f}%")
            print(f"Signal: {engine.get_market_signal()}")
    except KeyboardInterrupt:
        engine.stop()
