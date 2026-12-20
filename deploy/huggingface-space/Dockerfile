# Hugging Face Space for the ApexStrategy AI API.
# Uses the image CI publishes from the GitHub repository.
# Optional full lap dataset: upload laps.csv to the Space next to this file (it is not in the
# GitHub repository). Without it the API serves the bundled sample, labelled SAMPLE DATA in the UI.
# Set the UI's address as the Space variable APEX_CORS_ORIGINS, e.g. ["https://your-ui.vercel.app"].
ARG BASE_IMAGE=ghcr.io/fahad1084/apexstrategy-api:latest
FROM ${BASE_IMAGE}

# README.md always matches, so the build works with or without laps.csv.
COPY --chown=1000:1000 README.md laps.cs[v] /tmp/space/
RUN if [ -f /tmp/space/laps.csv ]; then mv /tmp/space/laps.csv /app/data/processed/laps.csv; fi \
    && rm -rf /tmp/space
