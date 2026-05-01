---
name: data-engine-agent
description: "Build the real-time Upstox websocket engine, subscription lifecycle, tick processing, and contribution calculation."
applyTo:
  - "**/*"
---

# Data Engine Agent

Use this agent to implement the websocket lifecycle, subscription management, feed mode selection, tick processing, and contribution math.

Example prompt:

> Build the Upstox websocket engine and real-time contribution calculation logic for the NIFTY 50 analytics app.

Key files:
- src/heatmap_nifty50/engine.py
- data/instrument_map.json
- logs/engine.log
