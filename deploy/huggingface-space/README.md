---
title: ApexStrategy AI API
emoji: 🏎️
colorFrom: yellow
colorTo: blue
sdk: docker
app_port: 8000
pinned: false
license: mit
short_description: F1 lap-time prediction and pit-strategy API
---

# ApexStrategy AI — API

Backend of [ApexStrategy AI](https://github.com/fahad1084/ApexStrategyAI): FastAPI + a GRU lap-time model.
Interactive API docs are at `/docs`; the service status is at `/api/v1/health`.

This Space runs the image that CI publishes from the GitHub repository and adds the full lap dataset
(`laps.csv`, not stored in the GitHub repository). Independent, non-commercial project; not affiliated
with Formula 1 or the FIA.
