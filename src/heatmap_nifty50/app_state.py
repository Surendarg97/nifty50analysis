from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

import streamlit as st

from heatmap_nifty50.config import APP_LOG_PATH, INSTRUMENT_MAP_PATH, LOG_DIR, TOKEN_FILE_PATH, WEIGHTS_PATH
from heatmap_nifty50.database import db
from heatmap_nifty50.engine import UpstoxNiftyContributionEngine

DEFAULT_REFRESH_SECONDS = 60


def build_logger() -> logging.Logger:
    LOG_DIR.mkdir(exist_ok=True)
    logger = logging.getLogger("nifty50.app")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not any(isinstance(handler, RotatingFileHandler) for handler in logger.handlers):
        handler = RotatingFileHandler(
            APP_LOG_PATH,
            maxBytes=2_000_000,
            backupCount=5,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    return logger


LOGGER = build_logger()


def get_token(show_input: bool = True) -> str:
    env_token = os.getenv("UPSTOX_ACCESS_TOKEN", "")
    stored_token = db.load_access_token() or ""
    file_token = ""
    if TOKEN_FILE_PATH.exists():
        file_token = TOKEN_FILE_PATH.read_text(encoding="utf-8").strip()

    effective_token = env_token or stored_token or file_token
    if "access_token" not in st.session_state:
        st.session_state["access_token"] = effective_token

    if show_input:
        token_value = st.sidebar.text_input(
            "Upstox access token",
            value=st.session_state.get("access_token", ""),
            type="password",
            key="access_token",
        ).strip()
    else:
        token_value = st.session_state.get("access_token", effective_token)

    if token_value and token_value != stored_token:
        db.save_access_token(token_value)

    return token_value


def read_recent_log_lines(path: Path, max_lines: int = 80) -> str:
    if not path.exists():
        return "Log file has not been created yet."
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[-max_lines:]) if lines else "Log file is empty."


def reset_engine() -> None:
    engine = st.session_state.get("engine")
    if engine is not None:
        engine.stop()
        LOGGER.info("Stopped existing engine from UI")
    st.session_state.pop("engine", None)
    st.session_state.pop("engine_key", None)
    st.session_state.pop("contribution_history", None)
    st.session_state.pop("contribution_history_last_tick", None)


def should_hold_for_error(error_text: str | None) -> bool:
    if not error_text:
        return False
    normalized = error_text.lower()
    return (
        "401" in normalized
        or "403" in normalized
        or "429" in normalized
        or "unauthorized" in normalized
        or "forbidden" in normalized
        or "too many requests" in normalized
    )


def get_engine(access_token: str, mode: str, start_stream: bool) -> UpstoxNiftyContributionEngine:
    engine_key = f"{access_token}:{mode}:{WEIGHTS_PATH.stat().st_mtime}:{INSTRUMENT_MAP_PATH.stat().st_mtime}"
    if st.session_state.get("engine_key") != engine_key:
        reset_engine()
        engine = UpstoxNiftyContributionEngine(
            access_token=access_token,
            weights_path=str(WEIGHTS_PATH),
            instrument_map_path=str(INSTRUMENT_MAP_PATH),
            mode=mode,
        )
        if start_stream and access_token:
            engine.start()
            LOGGER.info("Started engine from UI with mode=%s", mode)
        st.session_state["engine"] = engine
        st.session_state["engine_key"] = engine_key
    else:
        engine = st.session_state["engine"]
        status = engine.get_status()
        if (
            start_stream
            and access_token
            and not status.running
            and not should_hold_for_error(status.last_error)
        ):
            engine.start()
            LOGGER.info("Started existing engine from UI with mode=%s", mode)
    return st.session_state["engine"]
