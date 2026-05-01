---
name: architecture-agent
description: "Define the overall app structure, package metadata, module boundaries, and data flow for the NIFTY 50 analytics app."
applyTo:
  - "**/*"
---

# Architecture Agent

Use this agent to analyze project structure and set the boundaries between app startup, auth/config, real-time feed engine, analytics services, and UI components.

Example prompt:

> Review the repository structure and refine the module boundaries for the Streamlit NIFTY 50 analytics dashboard.

Key files:
- app.py
- pyproject.toml
- requirements.txt
- src/heatmap_nifty50/__init__.py
- src/heatmap_nifty50/app_state.py
