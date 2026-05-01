from __future__ import annotations

import streamlit as st
from typing import Any, Dict, List, Optional, Tuple, Union

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def metric_box(
    label: str,
    value: Union[str, float, int],
    delta: Optional[Union[str, float, int]] = None,
    delta_color: str = "normal",
    help_text: Optional[str] = None,
    key: Optional[str] = None,
) -> None:
    """Display a metric in a styled box with optional delta and help text."""
    with st.container():
        col1, col2 = st.columns([3, 1])
        with col1:
            if help_text:
                st.metric(label, value, delta, delta_color, help=help_text, key=key)
            else:
                st.metric(label, value, delta, delta_color, key=key)
        with col2:
            if delta is not None:
                color = {"increase": "green", "decrease": "red", "normal": "gray"}.get(delta_color, "gray")
                st.markdown(
                    f"<div style='text-align: right; color: {color}; font-weight: bold;'>"
                    f"{delta}</div>",
                    unsafe_allow_html=True,
                )


def contribution_heatmap(
    df: pd.DataFrame,
    title: str = "NIFTY 50 Contribution Heatmap",
    height: int = 600,
) -> go.Figure:
    """Create a heatmap visualization for stock contributions."""
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="No data available",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
            font=dict(size=20),
        )
        return fig

    # Prepare data for heatmap
    pivot_data = df.pivot_table(
        values="contribution",
        index="sector",
        columns="symbol",
        aggfunc="sum",
        fill_value=0,
    )

    # Create heatmap
    fig = go.Figure(
        data=go.Heatmap(
            z=pivot_data.values,
            x=pivot_data.columns,
            y=pivot_data.index,
            colorscale="RdYlGn",
            text=[[f"{val:.2f}" for val in row] for row in pivot_data.values],
            texttemplate="%{text}",
            textfont={"size": 10},
            hoverongaps=False,
        )
    )

    fig.update_layout(
        title=title,
        height=height,
        xaxis_title="Stock Symbol",
        yaxis_title="Sector",
        xaxis=dict(tickangle=-45),
    )

    return fig


def sector_pie_chart(
    df: pd.DataFrame,
    title: str = "Sector Contribution Distribution",
    height: int = 400,
) -> go.Figure:
    """Create a pie chart showing sector contributions."""
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="No data available",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
        )
        return fig

    sector_data = df.groupby("sector")["contribution"].sum().reset_index()

    fig = px.pie(
        sector_data,
        values="contribution",
        names="sector",
        title=title,
        height=height,
    )

    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(showlegend=False)

    return fig


def market_breadth_gauge(
    breadth_data: Dict[str, int],
    title: str = "Market Breadth",
) -> go.Figure:
    """Create a gauge chart showing market breadth."""
    total = breadth_data.get("total", 0)
    if total == 0:
        fig = go.Figure()
        fig.add_annotation(text="No data", x=0.5, y=0.5, showarrow=False)
        return fig

    positive = breadth_data.get("positive", 0)
    negative = breadth_data.get("negative", 0)

    # Calculate breadth ratio (positive / total)
    breadth_ratio = positive / total if total > 0 else 0

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=breadth_ratio * 100,
            title={"text": title},
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": "darkblue"},
                "steps": [
                    {"range": [0, 30], "color": "red"},
                    {"range": [30, 70], "color": "yellow"},
                    {"range": [70, 100], "color": "green"},
                ],
                "threshold": {
                    "line": {"color": "black", "width": 4},
                    "thickness": 0.75,
                    "value": breadth_ratio * 100,
                },
            },
        )
    )

    return fig


def price_chart(
    df: pd.DataFrame,
    title: str = "Price Chart",
    height: int = 400,
) -> go.Figure:
    """Create a candlestick chart for price data."""
    if df.empty or "timestamp" not in df.columns:
        fig = go.Figure()
        fig.add_annotation(text="No price data available", x=0.5, y=0.5, showarrow=False)
        return fig

    fig = go.Figure(
        data=[
            go.Candlestick(
                x=df["timestamp"],
                open=df["open"],
                high=df["high"],
                low=df["low"],
                close=df["close"],
                name="Price",
            )
        ]
    )

    fig.update_layout(
        title=title,
        height=height,
        xaxis_title="Time",
        yaxis_title="Price",
        xaxis_rangeslider_visible=False,
    )

    return fig


def contribution_treemap(
    df: pd.DataFrame,
    title: str = "Contribution Treemap",
    height: int = 500,
) -> go.Figure:
    """Create a treemap showing hierarchical contribution data."""
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No data available", x=0.5, y=0.5, showarrow=False)
        return fig

    # Prepare data for treemap
    tree_data = df.copy()
    tree_data["contribution_abs"] = tree_data["contribution"].abs()

    fig = px.treemap(
        tree_data,
        path=["sector", "symbol"],
        values="contribution_abs",
        color="contribution",
        color_continuous_scale="RdYlGn",
        title=title,
        height=height,
    )

    fig.update_layout(margin=dict(t=50, l=25, r=25, b=25))

    return fig


def status_indicator(
    status: str,
    label: str = "Status",
    color_map: Optional[Dict[str, str]] = None,
) -> None:
    """Display a status indicator with color coding."""
    if color_map is None:
        color_map = {
            "running": "green",
            "connected": "green",
            "stopped": "red",
            "disconnected": "red",
            "error": "red",
            "warning": "orange",
            "success": "green",
            "info": "blue",
        }

    color = color_map.get(status.lower(), "gray")

    st.markdown(
        f"""
        <div style="
            display: inline-block;
            padding: 4px 12px;
            border-radius: 12px;
            background-color: {color};
            color: white;
            font-weight: bold;
            text-align: center;
        ">
            {status.upper()}
        </div>
        <span style="margin-left: 10px; font-weight: bold;">{label}</span>
        """,
        unsafe_allow_html=True,
    )


def data_table_with_filters(
    df: pd.DataFrame,
    title: str = "Data Table",
    filters: Optional[List[str]] = None,
    height: int = 400,
) -> pd.DataFrame:
    """Display a data table with optional filters."""
    st.subheader(title)

    if df.empty:
        st.info("No data available")
        return df

    filtered_df = df.copy()

    if filters:
        cols = st.columns(len(filters))
        for i, filter_col in enumerate(filters):
            with cols[i]:
                if filter_col in df.columns:
                    unique_values = sorted(df[filter_col].dropna().unique())
                    if unique_values:
                        selected = st.multiselect(
                            f"Filter {filter_col}",
                            unique_values,
                            default=unique_values,
                            key=f"filter_{filter_col}",
                        )
                        if selected:
                            filtered_df = filtered_df[filtered_df[filter_col].isin(selected)]

    st.dataframe(filtered_df, height=height, use_container_width=True)
    return filtered_df