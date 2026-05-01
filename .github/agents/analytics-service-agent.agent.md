---
name: analytics-service-agent
description: "Implement historical candle retrieval, market brief calculations, pivot/swing analytics, and clean analytic data responses."
applyTo:
  - "**/*"
---

# Analytics Service Agent

Use this agent to implement data services that fetch candles, compute market briefs, pivot levels, swing bias, and validate service outputs.

Example prompt:

> Implement the analytics services for candle retrieval and market brief generation in the NIFTY 50 dashboard.

Key files:
- src/heatmap_nifty50/services/candles.py
- src/heatmap_nifty50/services/market_brief.py
