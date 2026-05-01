from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from streamlit_autorefresh import st_autorefresh

from heatmap_nifty50.app_state import (
    LOGGER,
    get_engine,
    get_token,
    read_recent_log_lines,
    reset_engine,
)
from heatmap_nifty50.services.auth import auth_service
from heatmap_nifty50.config import APP_LOG_PATH, BASE_DIR, DEFAULT_REFRESH_SECONDS, LOG_DIR
from heatmap_nifty50.ui.reference_chart import render_reference_chart


def _signed_metric(value: float) -> str:
    return f"{value:+.4f}%"


def _price_metric(value: object) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "-"
    if not np.isfinite(number):
        return "-"
    return f"{number:,.2f}"


def _signed_price_metric(value: object) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "-"
    if not np.isfinite(number):
        return "-"
    return f"{number:+,.2f}"


def _pct_delta(value: object) -> str | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(number):
        return None
    return f"{number:+.2f}%"


def _format_timestamp(value: str | None) -> str:
    return value.replace("T", " ") if value else "-"


def _handle_logout_query() -> None:
    if st.query_params.get("logout"):
        auth_service.logout()
        st.query_params.clear()
        st.session_state.page = "login"
        st.rerun()


def _logout_on_refresh_script() -> None:
    components.html(
        """
        <script>
        const navEntries = performance.getEntriesByType('navigation');
        const navType = navEntries.length > 0 ? navEntries[0].type : performance.navigation.type;
        if (navType === 'reload' || navType === 1) {
            const params = new URLSearchParams(window.location.search);
            if (params.get('logout') !== '1') {
                params.set('logout', '1');
                window.location.replace(window.location.pathname + '?' + params.toString());
            }
        }
        </script>
        """,
        height=0,
        scrolling=False,
    )


def _color_value(value: object) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    if not np.isfinite(number) or number == 0:
        return ""
    color = "#15803d" if number > 0 else "#b91c1c"
    return f"color: {color}; font-weight: 700"


def _display_table(df: pd.DataFrame) -> None:
    columns = [
        "symbol",
        "sector",
        "weight",
        "ltp",
        "prev_close",
        "change_pct",
        "contribution",
        "contribution_delta",
        "updated_at",
    ]
    display = df[columns].copy()
    display["updated_at"] = display["updated_at"].fillna("-")
    styled = (
        display.style.format(
            {
                "weight": "{:.2f}",
                "ltp": "{:.2f}",
                "prev_close": "{:.2f}",
                "change_pct": "{:+.3f}",
                "contribution": "{:+.4f}",
                "contribution_delta": "{:+.4f}",
            },
            na_rep="-",
        )
        .map(_color_value, subset=["change_pct", "contribution", "contribution_delta"])
    )
    st.dataframe(styled, use_container_width=True, hide_index=True)


def _contribution_chart(df: pd.DataFrame) -> None:
    chart_df = df[["symbol", "sector", "contribution", "contribution_delta", "change_pct"]].copy()
    chart_df = chart_df.sort_values("contribution", ascending=True)
    st.vega_lite_chart(
        chart_df,
        {
            "height": 620,
            "mark": {"type": "bar", "tooltip": True},
            "encoding": {
                "y": {"field": "symbol", "type": "nominal", "sort": None, "title": None},
                "x": {"field": "contribution", "type": "quantitative", "title": "Contribution (%)"},
                "color": {
                    "condition": {"test": "datum.contribution >= 0", "value": "#16a34a"},
                    "value": "#dc2626",
                },
                "tooltip": [
                    {"field": "symbol", "type": "nominal"},
                    {"field": "sector", "type": "nominal"},
                    {"field": "change_pct", "type": "quantitative", "format": "+.3f"},
                    {"field": "contribution", "type": "quantitative", "format": "+.4f"},
                    {"field": "contribution_delta", "type": "quantitative", "format": "+.4f"},
                ],
            },
        },
        use_container_width=True,
    )


def _sector_chart(sector_df: pd.DataFrame) -> None:
    chart_df = sector_df.sort_values("contribution", ascending=True)
    st.vega_lite_chart(
        chart_df,
        {
            "height": 360,
            "mark": {"type": "bar", "tooltip": True},
            "encoding": {
                "y": {"field": "sector", "type": "nominal", "sort": None, "title": None},
                "x": {"field": "contribution", "type": "quantitative", "title": "Sector Contribution (%)"},
                "color": {
                    "condition": {"test": "datum.contribution >= 0", "value": "#16a34a"},
                    "value": "#dc2626",
                },
                "tooltip": [
                    {"field": "sector", "type": "nominal"},
                    {"field": "weight", "type": "quantitative", "format": ".2f"},
                    {"field": "change_pct", "type": "quantitative", "format": "+.3f"},
                    {"field": "contribution", "type": "quantitative", "format": "+.4f"},
                    {"field": "contribution_delta", "type": "quantitative", "format": "+.4f"},
                    {"field": "active", "type": "quantitative"},
                ],
            },
        },
        use_container_width=True,
    )


def _append_contribution_history(status, df: pd.DataFrame, total_contribution: float) -> None:
    if not status.last_tick_at or df.empty:
        return

    last_tick = status.last_tick_at
    if st.session_state.get("contribution_history_last_tick") == last_tick:
        return

    snapshot_df = df.copy()
    snapshot_df["change_pct"] = snapshot_df["change_pct"].fillna(0.0)

    positive_count = int((snapshot_df["change_pct"] > 0).sum())
    negative_count = int((snapshot_df["change_pct"] < 0).sum())
    neutral_count = int((snapshot_df["change_pct"] == 0).sum())
    positive_weight = float(snapshot_df.loc[snapshot_df["change_pct"] > 0, "weight"].sum())
    negative_weight = float(snapshot_df.loc[snapshot_df["change_pct"] < 0, "weight"].sum())
    neutral_weight = float(snapshot_df.loc[snapshot_df["change_pct"] == 0, "weight"].sum())
    positive_contribution = float(snapshot_df.loc[snapshot_df["contribution"] > 0, "contribution"].sum())
    negative_contribution = float(snapshot_df.loc[snapshot_df["contribution"] < 0, "contribution"].sum())

    history = st.session_state.setdefault("contribution_history", [])
    history.append(
        {
            "timestamp": last_tick,
            "positive_count": positive_count,
            "negative_count": negative_count,
            "neutral_count": neutral_count,
            "positive_weight": positive_weight,
            "negative_weight": negative_weight,
            "neutral_weight": neutral_weight,
            "positive_contribution": positive_contribution,
            "negative_contribution": negative_contribution,
            "total_contribution": float(total_contribution),
        }
    )

    if len(history) > 240:
        history.pop(0)

    st.session_state["contribution_history_last_tick"] = last_tick


def _render_contribution_history_charts() -> None:
    history = pd.DataFrame(st.session_state.get("contribution_history", []))
    if history.empty:
        st.info("Live contribution trend charts will appear here once market updates start.")
        return

    history["timestamp"] = pd.to_datetime(history["timestamp"], errors="coerce")
    history = history.sort_values("timestamp")

    st.markdown("### Contribution Trend History")
    st.markdown(
        "Track how the count of positive, negative, and neutral stocks evolves over time, along with the relative weight distribution of positive and negative contributions."
    )

    st.vega_lite_chart(
        history,
        {
            "height": 320,
            "mark": {"type": "line", "point": True},
            "encoding": {
                "x": {"field": "timestamp", "type": "temporal", "title": "Time"},
                "y": {"field": "value", "type": "quantitative", "title": "Count"},
                "color": {"field": "metric", "type": "nominal", "title": "Series"},
                "tooltip": [
                    {"field": "timestamp", "type": "temporal"},
                    {"field": "metric", "type": "nominal"},
                    {"field": "value", "type": "quantitative"},
                ],
            },
            "transform": [
                {"fold": ["positive_count", "negative_count", "neutral_count"], "as": ["metric", "value"]}
            ],
        },
        use_container_width=True,
    )

    st.markdown("### Weightage Trend")
    st.markdown(
        "Track how stock weight exposure shifts between positive, negative, and neutral positions as contributions change over time."
    )
    st.vega_lite_chart(
        history,
        {
            "height": 320,
            "mark": {"type": "line", "point": True},
            "encoding": {
                "x": {"field": "timestamp", "type": "temporal", "title": "Time"},
                "y": {"field": "value", "type": "quantitative", "title": "Weight Sum"},
                "color": {"field": "metric", "type": "nominal", "title": "Series"},
                "tooltip": [
                    {"field": "timestamp", "type": "temporal"},
                    {"field": "metric", "type": "nominal"},
                    {"field": "value", "type": "quantitative"},
                ],
            },
            "transform": [
                {"fold": ["positive_weight", "negative_weight", "neutral_weight"], "as": ["metric", "value"]}
            ],
        },
        use_container_width=True,
    )


def render_contribution_dashboard() -> None:
    st.set_page_config(
        page_title="NIFTY 50 Contribution Monitor",
        page_icon=None,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _handle_logout_query()
    _logout_on_refresh_script()
    auth_service.require_auth()
    st.markdown(
        """
        <style>
        .block-container {padding-top: 1.5rem;}
        div[data-testid="stMetricValue"] {font-size: 1.85rem;}
        </style>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        if "stream_enabled" not in st.session_state:
            st.session_state["stream_enabled"] = False

        st.markdown("### Navigation")
        if st.button("Home", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
        if st.button("Logout", use_container_width=True):
            auth_service.logout()
            st.session_state.page = "login"
            st.rerun()

        st.markdown("---")
        access_token = get_token(show_input=False)
        mode = st.selectbox("Feed mode", ["full", "ltpc"], index=0)
        refresh_seconds = int(
            st.number_input("Refresh seconds", min_value=10, max_value=300, value=DEFAULT_REFRESH_SECONDS)
        )
        auto_refresh = st.toggle("Auto-refresh", value=True)

        start_disabled = not bool(access_token)
        if st.button("Start stream", use_container_width=True, disabled=start_disabled):
            st.session_state["stream_enabled"] = True
            reset_engine()
            st.rerun()
        if st.button("Stop stream", use_container_width=True):
            st.session_state["stream_enabled"] = False
            reset_engine()
            st.rerun()
        if st.button("Restart stream", use_container_width=True, disabled=start_disabled):
            st.session_state["stream_enabled"] = True
            reset_engine()
            st.rerun()
        if st.button("Back to Home", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()
        st.caption(f"Logs: {LOG_DIR}")

    try:
        engine = get_engine(access_token, mode, st.session_state.get("stream_enabled", False))
    except Exception as exc:
        LOGGER.exception("Failed to initialize dashboard engine")
        st.error(str(exc))
        st.stop()

    status = engine.get_status()
    df = engine.get_dataframe()
    sector_df = engine.get_sector_summary()
    market_snapshot = engine.get_market_snapshot()
    breadth = engine.get_breadth_summary()
    total_contribution = engine.get_total_contribution()
    signal = engine.get_market_signal()
    active_symbols = int(df["ltp"].notna().sum()) if not df.empty else 0
    nifty_index = market_snapshot.get("NIFTY50_INDEX", {})
    nifty_future = market_snapshot.get("NIFTY50_FUTURE", {})
    fut_spread = np.nan
    try:
        if np.isfinite(float(nifty_index.get("ltp"))) and np.isfinite(float(nifty_future.get("ltp"))):
            fut_spread = float(nifty_future["ltp"]) - float(nifty_index["ltp"])
    except (TypeError, ValueError):
        fut_spread = np.nan

    st.title("NIFTY 50 Real-Time Contribution Monitor")

    metric_cols = st.columns(7)
    metric_cols[0].metric("NIFTY 50", _price_metric(nifty_index.get("ltp")), delta=_pct_delta(nifty_index.get("change_pct")))
    metric_cols[1].metric(
        "NIFTY Fut",
        _price_metric(nifty_future.get("ltp")),
        delta=_pct_delta(nifty_future.get("change_pct")),
        help=str(nifty_future.get("trading_symbol") or "Nearest NIFTY future"),
    )
    metric_cols[2].metric("Fut - Spot", _signed_price_metric(fut_spread))
    metric_cols[3].metric("Contribution", _signed_metric(total_contribution))
    metric_cols[4].metric("Positive", f"{breadth['positive']}/{breadth['active']}")
    metric_cols[5].metric("Negative", f"{breadth['negative']}/{breadth['active']}")
    metric_cols[6].metric("Momentum", signal)

    status_cols = st.columns(2)
    status_cols[0].caption(f"Active symbols: {active_symbols}/{len(df)}")
    status_cols[1].caption(f"Last tick: {_format_timestamp(status.last_tick_at)}")

    if status.last_error:
        st.warning(status.last_error)
        if status.next_retry_at:
            st.info(f"Next reconnect attempt: {_format_timestamp(status.next_retry_at)}")
    elif not access_token:
        st.info("Enter an Upstox access token, then click Start stream.")
    elif not st.session_state.get("stream_enabled", False):
        st.info("Stream is stopped. Click Start stream when you are ready to connect.")
    elif not status.connected:
        st.info("Connecting to Upstox market data feed.")

    with st.expander("Connection status"):
        st.write(
            {
                "stream_enabled": st.session_state.get("stream_enabled", False),
                "engine_running": status.running,
                "websocket_connected": status.connected,
                "subscribed_count": status.subscribed_count,
                "reconnect_attempts": status.reconnect_attempts,
                "next_retry_at": status.next_retry_at,
                "last_tick_at": status.last_tick_at,
                "last_error": status.last_error,
                "nifty_index_key": nifty_index.get("instrument_key"),
                "nifty_future_key": nifty_future.get("instrument_key"),
                "nifty_future_symbol": nifty_future.get("trading_symbol"),
                "nifty_future_expiry": nifty_future.get("expiry"),
                "positive_symbols": breadth["positive"],
                "negative_symbols": breadth["negative"],
            }
        )

    render_reference_chart(access_token, market_snapshot)

    _append_contribution_history(status, df, total_contribution)
    _render_contribution_history_charts()

    top_col, bottom_col = st.columns(2)
    with top_col:
        st.subheader("Top 10 Contributors")
        _display_table(df.sort_values("contribution", ascending=False).head(10))

    with bottom_col:
        st.subheader("Bottom 10 Contributors")
        _display_table(df.sort_values("contribution", ascending=True).head(10))

    st.subheader("Contribution Bar Chart")
    _contribution_chart(df)

    st.subheader("Sector Contribution Summary")
    _sector_chart(sector_df)
    _display_table(
        sector_df.rename(columns={"active": "updated_at"})
        .assign(symbol=lambda frame: frame["sector"], prev_close=np.nan, ltp=np.nan)
        [["symbol", "sector", "weight", "ltp", "prev_close", "change_pct", "contribution", "contribution_delta", "updated_at"]]
    )

    st.subheader("All Stocks")
    _display_table(df.sort_values("contribution", ascending=False))

    if auto_refresh:
        st_autorefresh(interval=refresh_seconds * 1000, key="market_data_refresh")

    with st.sidebar.expander("Debug logs"):
        st.markdown(f"**App log**  \n`{APP_LOG_PATH}`")
        st.code(read_recent_log_lines(APP_LOG_PATH), language="text")
        st.markdown(f"**Engine log**  \n`{BASE_DIR / 'logs' / 'engine.log'}`")
        st.code(read_recent_log_lines(BASE_DIR / "logs" / "engine.log"), language="text")
