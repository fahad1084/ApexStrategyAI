# Hugging Face Space for the ApexStrategy AI API.
# Uses the image CI publishes from the GitHub repository and adds the full lap dataset,
# which is uploaded to the Space next to this file (it is not in the GitHub repository).
# Set the UI's address as the Space variable APEX_CORS_ORIGINS, e.g. ["https://your-ui.vercel.app"].
ARG BASE_IMAGE=ghcr.io/fahad1084/apexstrategy-api:latest
FROM ${BASE_IMAGE}

COPY --chown=1000:1000 laps.csv /app/data/processed/laps.csv
