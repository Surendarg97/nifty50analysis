---
name: streamlit-ui-agent
description: "Build the Streamlit UI: home page, contribution dashboard, navigation, charts, controls, and debug panels."
applyTo:
  - "**/*"
---

# Streamlit UI Agent

Use this agent to create or improve the Streamlit pages, dashboard navigation, chart rendering, and debug/log display.

Example prompt:

> Build a polished multi-page Streamlit UI for the NIFTY 50 analytics dashboard, including home launchpad and contribution monitor.

Key files:
- app.py
- src/heatmap_nifty50/ui/home_dashboard.py
- src/heatmap_nifty50/ui/contribution_dashboard.py
- src/heatmap_nifty50/ui/reference_chart.py
- src/heatmap_nifty50/ui/components
