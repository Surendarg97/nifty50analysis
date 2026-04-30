from __future__ import annotations

import streamlit as st

from heatmap_nifty50.app_state import get_token
from heatmap_nifty50.services.market_brief import build_market_brief


def _metric_box(title: str, value: str, delta: str | None = None) -> None:
    st.metric(title, value, delta=delta)


def render_home_dashboard() -> None:
    st.set_page_config(
        page_title="Market Workspace",
        page_icon=None,
        layout="wide",
    )
    st.markdown(
        """
        <style>
        .block-container {padding-top: 1.2rem; max-width: 1400px;}
        .home-hero {
            background: linear-gradient(135deg, #fff7ed 0%, #f8fafc 55%, #ecfeff 100%);
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            padding: 1.5rem 1.6rem;
            margin-bottom: 1rem;
        }
        .brief-card {
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            padding: 1rem 1.1rem;
            background: #ffffff;
            min-height: 148px;
        }
        .brief-label {
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #64748b;
        }
        .brief-value {
            font-size: 1.65rem;
            font-weight: 700;
            color: #0f172a;
            margin-top: 0.25rem;
        }
        .brief-note {
            color: #475569;
            font-size: 0.95rem;
            margin-top: 0.6rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        access_token = get_token()
        st.caption("This home page is the launchpad for analytics modules.")

    st.markdown(
        """
        <div class="home-hero">
            <div style="font-size:0.82rem; text-transform:uppercase; letter-spacing:0.08em; color:#9a3412;">Trading Workspace</div>
            <div style="font-size:2.4rem; font-weight:800; color:#111827; margin-top:0.2rem;">NIFTY Decision Center</div>
            <div style="font-size:1rem; color:#475569; margin-top:0.55rem; max-width:900px;">
                Central place for live contribution analytics, trade context, and future decision modules.
                New workflows can be added here as dedicated pages without disturbing the existing dashboard.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    nav_col, reserved_col = st.columns([1.3, 1])
    with nav_col:
        st.subheader("Modules")
        st.write("Use this page as the entry point. Each workflow should live as its own page and be reachable from here.")
        if st.button("Open NIFTY 50 Contribution Monitor", use_container_width=True, type="primary"):
            st.switch_page("pages/01_NIFTY50_Contribution.py")
    with reserved_col:
        st.subheader("Pipeline")
        st.info("Reserved for upcoming pages: strategy lab, alerts, options view, execution checklist, and journal.")

    st.subheader("NIFTY 50 Trade Brief")
    if not access_token:
        st.info("Enter an Upstox access token in the sidebar to load the market brief.")
        return

    try:
        brief = build_market_brief(access_token)
    except Exception as exc:
        st.warning(str(exc))
        return

    spot = brief["spot"]
    future = brief.get("future")
    intraday = brief["intraday"]
    swing = brief["swing"]

    top_metrics = st.columns(5)
    top_metrics[0].metric("NIFTY Spot", f"{spot['price']:,.2f}", f"{spot['change_pct']:+.2f}%")
    if future:
        top_metrics[1].metric("NIFTY Fut", f"{future['price']:,.2f}", f"{future['spread']:+.2f}")
    else:
        top_metrics[1].metric("NIFTY Fut", "-", None)
    top_metrics[2].metric("Intraday Bias", intraday["bias"])
    top_metrics[3].metric("Swing Bias", swing["bias"])
    top_metrics[4].metric("Day Range", f"{intraday['day_range']:,.2f}")

    brief_cols = st.columns(3)
    brief_cols[0].markdown(
        f"""
        <div class="brief-card">
            <div class="brief-label">Intraday Levels</div>
            <div class="brief-value">{intraday['pivot']:,.2f}</div>
            <div class="brief-note">Pivot</div>
            <div class="brief-note">S1 {intraday['support_1']:,.2f} | S2 {intraday['support_2']:,.2f}</div>
            <div class="brief-note">R1 {intraday['resistance_1']:,.2f} | R2 {intraday['resistance_2']:,.2f}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    brief_cols[1].markdown(
        f"""
        <div class="brief-card">
            <div class="brief-label">Swing Map</div>
            <div class="brief-value">{swing['pivot']:,.2f}</div>
            <div class="brief-note">Weekly pivot</div>
            <div class="brief-note">8-week high {swing['weekly_high']:,.2f}</div>
            <div class="brief-note">8-week low {swing['weekly_low']:,.2f}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    future_text = future["instrument"].trading_symbol if future else "Future contract unavailable"
    spread_text = f"{future['spread']:+.2f}" if future else "-"
    brief_cols[2].markdown(
        f"""
        <div class="brief-card">
            <div class="brief-label">Derivatives Context</div>
            <div class="brief-value">{spread_text}</div>
            <div class="brief-note">Futures premium / discount to spot</div>
            <div class="brief-note">{future_text}</div>
            <div class="brief-note">Use together with breadth and contribution page for confirmation.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("Trade Factors")
    factor_cols = st.columns(len(brief["factors"]))
    for index, factor in enumerate(brief["factors"]):
        factor_cols[index].markdown(
            f"""
            <div class="brief-card">
                <div class="brief-label">Factor {index + 1}</div>
                <div class="brief-note" style="margin-top:0.4rem;">{factor}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
