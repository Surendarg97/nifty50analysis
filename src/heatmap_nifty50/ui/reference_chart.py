from __future__ import annotations

from typing import Any, Dict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from heatmap_nifty50.services.candles import TIMEFRAMES, UpstoxCandleClient


def render_reference_chart(access_token: str, market_snapshot: Dict[str, Dict[str, Any]]) -> None:
    st.subheader("Reference Chart")

    index_snapshot = market_snapshot.get("NIFTY50_INDEX", {})
    future_snapshot = market_snapshot.get("NIFTY50_FUTURE", {})
    instruments = {
        "NIFTY 50 Spot": index_snapshot.get("instrument_key", ""),
        str(future_snapshot.get("trading_symbol") or "NIFTY Future"): future_snapshot.get("instrument_key", ""),
    }

    control_cols = st.columns([2, 4])
    instrument_label = control_cols[0].selectbox(
        "Instrument",
        options=list(instruments.keys()),
        key="chart_instrument",
    )
    timeframe = control_cols[1].segmented_control(
        "Timeframe",
        options=list(TIMEFRAMES.keys()),
        default="15m",
        key="chart_timeframe",
    )

    instrument_key = instruments[instrument_label]
    if not access_token:
        st.info("Enter an Upstox access token to load historical candles.")
        return
    if not instrument_key:
        st.warning("Selected instrument is not available yet.")
        return

    try:
        candles, selected_timeframe = load_candles(access_token, instrument_key, timeframe)
    except Exception as exc:
        st.warning(str(exc))
        return

    if candles.empty:
        st.info("No candles returned for the selected instrument and timeframe.")
        return

    chart = build_candlestick_figure(candles, instrument_label, selected_timeframe.label)
    st.plotly_chart(chart, use_container_width=True, config={"displaylogo": False})


@st.cache_data(ttl=60, show_spinner=False)
def load_candles(access_token: str, instrument_key: str, timeframe: str) -> tuple[pd.DataFrame, Any]:
    client = UpstoxCandleClient(access_token)
    return client.get_candles(instrument_key, timeframe)


def build_candlestick_figure(candles: pd.DataFrame, instrument_label: str, timeframe_label: str) -> go.Figure:
    increasing_color = "#16a34a"
    decreasing_color = "#dc2626"

    figure = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.76, 0.24],
    )
    figure.add_trace(
        go.Candlestick(
            x=candles["timestamp"],
            open=candles["open"],
            high=candles["high"],
            low=candles["low"],
            close=candles["close"],
            increasing_line_color=increasing_color,
            increasing_fillcolor=increasing_color,
            decreasing_line_color=decreasing_color,
            decreasing_fillcolor=decreasing_color,
            name="OHLC",
        ),
        row=1,
        col=1,
    )

    volume_colors = [
        increasing_color if close_price >= open_price else decreasing_color
        for open_price, close_price in zip(candles["open"], candles["close"])
    ]
    figure.add_trace(
        go.Bar(
            x=candles["timestamp"],
            y=candles["volume"],
            marker_color=volume_colors,
            name="Volume",
            opacity=0.5,
        ),
        row=2,
        col=1,
    )

    figure.update_layout(
        height=620,
        margin={"l": 8, "r": 8, "t": 44, "b": 8},
        title={"text": f"{instrument_label} - {timeframe_label}", "x": 0.01, "xanchor": "left"},
        paper_bgcolor="white",
        plot_bgcolor="white",
        hovermode="x unified",
        xaxis_rangeslider_visible=False,
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
    )
    figure.update_xaxes(showgrid=True, gridcolor="#e5e7eb", showline=True, linecolor="#d1d5db")
    figure.update_yaxes(showgrid=True, gridcolor="#e5e7eb", showline=True, linecolor="#d1d5db", row=1, col=1)
    figure.update_yaxes(showgrid=True, gridcolor="#f1f5f9", showline=True, linecolor="#d1d5db", row=2, col=1)
    return figure
