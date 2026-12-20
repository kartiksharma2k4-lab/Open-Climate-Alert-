# OpenClimateAlert v0.1

OpenClimateAlert is a small, open-source Streamlit dashboard for checking weather, heat, rainfall, river-discharge context, and recent global earthquakes. It starts with New Delhi, Mumbai, Tokyo, Miami, and Rotterdam, and lets you add locations by latitude and longitude.

**Important:** This is an educational awareness tool, not an official warning service. Risk levels use simple generic thresholds. The Open-Meteo Flood API's river-discharge forecast is not a river-height or flood-stage measurement and is shown for context only. Always follow local authorities.

## Run it in 3 steps

1. **Install Python.** Install Python 3.10 or newer from https://www.python.org/downloads/ (on Windows, enable “Add Python to PATH”).
2. **Install the app files.** Unzip this project, open a terminal in the `open-climate-alert-v0.1` folder, and run:
   ```bash
   python -m pip install -r requirements.txt
   ```
3. **Start the dashboard.** In the same folder, run:
   ```bash
   streamlit run app.py
   ```
   Streamlit will print a local web address (usually http://localhost:8501). Open it in your browser.

No API keys are required. The app needs an internet connection to retrieve live data. If a location or provider is temporarily unavailable, refresh later.

## Data sources

- Open-Meteo Forecast API: https://open-meteo.com/en/docs
- Open-Meteo Flood API: https://open-meteo.com/en/docs/flood-api
- USGS Earthquake GeoJSON feeds: https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php

## License

This project is licensed under the GNU Affero General Public License, version 3 (AGPL-3.0). See `LICENSE`.
