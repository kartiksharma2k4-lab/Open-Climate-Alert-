"""
OpenClimateAlert v0.1
Open-source, zero-API-key climate and hazard awareness dashboard.
Data providers: Open-Meteo (weather, flood, marine where available) and USGS (earthquakes).
This is an informational tool, not an official warning system. Always follow local authorities.
"""
from datetime import datetime, timezone
import math
import requests
import pandas as pd
import pydeck as pdk
import streamlit as st

st.set_page_config(page_title="OpenClimateAlert", page_icon="🌍", layout="wide")
st.title("🌍 OpenClimateAlert")
st.caption("Live weather, heat and flood awareness · Open data · v0.1")
st.warning(
    "Informational awareness only — not an official emergency alert or substitute for "
    "local authorities. Data availability and update intervals vary by provider."
)

DEFAULT_CITIES = [
    {"name": "New Delhi", "lat": 28.6139, "lon": 77.2090},
    {"name": "Mumbai", "lat": 19.0760, "lon": 72.8777},
    {"name": "Tokyo", "lat": 35.6762, "lon": 139.6503},
    {"name": "Miami", "lat": 25.7617, "lon": -80.1918},
    {"name": "Rotterdam", "lat": 51.9244, "lon": 4.4777},
]
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FLOOD_URL = "https://flood-api.open-meteo.com/v1/flood"
USGS_URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson"

# Thresholds are deliberately transparent, generic screening heuristics—not official warnings.
def risk_score(temp_c, precip_mm, river_m=None, river_baseline=None, wind_kmh=0):
    score = 0
    if temp_c is not None:
        if temp_c >= 42: score += 4
        elif temp_c >= 38: score += 3
        elif temp_c >= 35: score += 2
        elif temp_c >= 32: score += 1
    if precip_mm is not None:
        if precip_mm >= 100: score += 4
        elif precip_mm >= 60: score += 3
        elif precip_mm >= 30: score += 2
        elif precip_mm >= 15: score += 1
    if river_m is not None and river_baseline is not None:
        delta = river_m - river_baseline
        if delta >= 2.0: score += 4
        elif delta >= 1.0: score += 3
        elif delta >= 0.5: score += 2
        elif delta >= 0.2: score += 1
    if wind_kmh is not None:
        if wind_kmh >= 100: score += 3
        elif wind_kmh >= 70: score += 2
        elif wind_kmh >= 45: score += 1
    if score >= 8: return "CRITICAL", score
    if score >= 5: return "HIGH", score
    if score >= 3: return "MODERATE", score
    return "LOW", score


def action_brief(level, temp_c, precip_mm, language="English"):
    en = {
        "LOW": "Conditions look relatively calm in the available data. Stay informed and keep normal precautions.",
        "MODERATE": "Use caution. Check local forecasts, limit strenuous outdoor activity during heat, and watch for waterlogging.",
        "HIGH": "Take protective action: avoid unnecessary exposure, secure loose outdoor items, avoid flooded roads, and check on vulnerable people.",
        "CRITICAL": "Potentially dangerous conditions are indicated. Follow official emergency instructions, move to a safer location if advised, and contact local emergency services when needed.",
    }
    hi = {
        "LOW": "उपलब्ध आँकड़ों के अनुसार स्थिति अपेक्षाकृत सामान्य है। मौसम की जानकारी लेते रहें और सामान्य सावधानियाँ रखें।",
        "MODERATE": "सावधानी रखें। स्थानीय मौसम पूर्वानुमान देखें, तेज़ गर्मी में कठिन बाहरी गतिविधियाँ सीमित करें और जलभराव पर ध्यान दें।",
        "HIGH": "सुरक्षा के कदम उठाएँ: अनावश्यक बाहर निकलना टालें, खुले सामान को सुरक्षित करें, बाढ़ के पानी वाली सड़कों से दूर रहें और संवेदनशील लोगों का हाल पूछें।",
        "CRITICAL": "आँकड़े संभावित खतरनाक स्थिति दिखाते हैं। आधिकारिक आपात निर्देशों का पालन करें, सलाह मिलने पर सुरक्षित स्थान पर जाएँ और आवश्यकता पड़ने पर स्थानीय आपात सेवा से संपर्क करें।",
    }
    return (hi if language == "Hindi" else en)[level]


def get_json(url, params=None, timeout=18):
    response = requests.get(url, params=params, timeout=timeout,
                            headers={"User-Agent": "OpenClimateAlert/0.1"})
    response.raise_for_status()
    return response.json()


@st.cache_data(ttl=600, show_spinner=False)
def fetch_city_weather(lat, lon):
    params = {
        "latitude": lat, "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,wind_speed_10m",
        "hourly": "temperature_2m,precipitation,precipitation_probability",
        "forecast_days": 2, "timezone": "auto",
    }
    return get_json(FORECAST_URL, params)


@st.cache_data(ttl=900, show_spinner=False)
def fetch_flood(lat, lon):
    # Open-Meteo Flood API provides river-discharge forecasts; some locations may lack coverage.
    return get_json(FLOOD_URL, {
        "latitude": lat, "longitude": lon,
        "daily": "river_discharge", "forecast_days": 2,
    })


@st.cache_data(ttl=300, show_spinner=False)
def fetch_earthquakes():
    return get_json(USGS_URL)


def safe_float(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def latest_value(payload, section, key):
    values = payload.get(section, {}).get(key, [])
    return safe_float(values[0]) if values else None


def collect_city(city):
    weather = fetch_city_weather(city["lat"], city["lon"])
    current = weather.get("current", {})
    temp = safe_float(current.get("temperature_2m"))
    apparent = safe_float(current.get("apparent_temperature"))
    precip_now = safe_float(current.get("precipitation")) or 0.0
    wind = safe_float(current.get("wind_speed_10m")) or 0.0
    hourly = weather.get("hourly", {})
    rain_values = [safe_float(x) for x in hourly.get("precipitation", [])[:24]]
    rain_24h = sum(x for x in rain_values if x is not None) if rain_values else precip_now
    flood = None
    try:
        flood_data = fetch_flood(city["lat"], city["lon"])
        flood = latest_value(flood_data, "daily", "river_discharge")
    except Exception:
        pass
    # The Flood API value is a discharge forecast, not a local river-height or flood threshold.
    level, score = risk_score(temp, rain_24h, wind_kmh=wind)
    return {
        **city, "temperature_c": temp, "feels_like_c": apparent,
        "rain_24h_mm": round(rain_24h, 1), "wind_kmh": wind,
        "river_discharge": flood, "risk": level, "score": score,
        "updated": current.get("time", "Unavailable"),
    }


def fmt(value, suffix=""):
    return "—" if value is None else f"{value:.1f}{suffix}"


if "cities" not in st.session_state:
    st.session_state.cities = [dict(x) for x in DEFAULT_CITIES]

with st.sidebar:
    st.header("Locations")
    st.write("Five locations are included by default.")
    with st.form("add_location", clear_on_submit=True):
        name = st.text_input("Location name", placeholder="e.g. Bengaluru")
        lat = st.number_input("Latitude", min_value=-90.0, max_value=90.0, value=12.9716, format="%.4f")
        lon = st.number_input("Longitude", min_value=-180.0, max_value=180.0, value=77.5946, format="%.4f")
        submitted = st.form_submit_button("Add custom coordinates")
        if submitted:
            clean_name = name.strip() or f"Custom ({lat:.2f}, {lon:.2f})"
            if any(c["name"].casefold() == clean_name.casefold() for c in st.session_state.cities):
                st.error("A location with that name already exists.")
            else:
                st.session_state.cities.append({"name": clean_name, "lat": float(lat), "lon": float(lon)})
                st.success(f"Added {clean_name}.")
    if st.button("Restore default cities"):
        st.session_state.cities = [dict(x) for x in DEFAULT_CITIES]
        st.rerun()
    language = st.selectbox("Action brief language", ["English", "Hindi"])

st.subheader("Local conditions")
if st.button("Refresh live data", type="primary"):
    st.cache_data.clear()

city_rows = []
errors = []
progress = st.progress(0)
for index, city in enumerate(st.session_state.cities):
    try:
        city_rows.append(collect_city(city))
    except requests.RequestException as exc:
        errors.append(f"{city['name']}: network/API error ({exc})")
    except (KeyError, TypeError, ValueError) as exc:
        errors.append(f"{city['name']}: unexpected data format ({exc})")
    progress.progress((index + 1) / max(len(st.session_state.cities), 1))
progress.empty()

if errors:
    with st.expander(f"{len(errors)} location(s) could not be loaded"):
        for error in errors: st.write("• " + error)

if city_rows:
    df = pd.DataFrame(city_rows)
    order = {"CRITICAL": 0, "HIGH": 1, "MODERATE": 2, "LOW": 3}
    df["_order"] = df["risk"].map(order)
    df = df.sort_values("_order").drop(columns="_order")
    cols = st.columns(4)
    for col, level in zip(cols, ["CRITICAL", "HIGH", "MODERATE", "LOW"]):
        col.metric(level, int((df["risk"] == level).sum()))
    display = df[["name", "temperature_c", "feels_like_c", "rain_24h_mm", "wind_kmh", "river_discharge", "risk", "updated"]].copy()
    display.columns = ["Location", "Temp °C", "Feels like °C", "Rain 24h mm", "Wind km/h", "River discharge m³/s*", "Risk", "Provider time"]
    st.dataframe(display, use_container_width=True, hide_index=True)
    st.caption("*River discharge is a forecasted flow estimate, not a flood-stage measurement. It is displayed for context and is not included in the risk score.")
    st.subheader("Action briefs")
    for row in city_rows:
        with st.expander(f"{row['name']} · {row['risk']}"):
            st.write(action_brief(row["risk"], row["temperature_c"], row["rain_24h_mm"], language))
            st.caption(f"Temperature: {fmt(row['temperature_c'], ' °C')} · 24-hour precipitation forecast: {fmt(row['rain_24h_mm'], ' mm')} · Wind: {fmt(row['wind_kmh'], ' km/h')}")

    st.subheader("Interactive location map")
    map_df = pd.DataFrame(city_rows)
    map_df["color"] = map_df["risk"].map({
        "LOW": [46, 160, 67], "MODERATE": [245, 190, 45],
        "HIGH": [235, 120, 35], "CRITICAL": [210, 45, 45],
    })
    layer = pdk.Layer(
        "ScatterplotLayer", data=map_df, get_position="[lon, lat]",
        get_fill_color="color", get_radius=18000, pickable=True, opacity=0.8,
        stroked=True, get_line_color=[35, 35, 35], line_width_min_pixels=1,
    )
    view = pdk.ViewState(latitude=float(map_df["lat"].mean()), longitude=float(map_df["lon"].mean()),
                         zoom=1, pitch=0)
    st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view,
                             tooltip={"text": "{name}\\nRisk: {risk}\\nTemperature: {temperature_c} °C"}))

st.subheader("Global earthquakes · USGS")
try:
    quake_data = fetch_earthquakes()
    features = quake_data.get("features", [])
    quake_rows = []
    for feature in features:
        props = feature.get("properties", {})
        coords = feature.get("geometry", {}).get("coordinates", [None, None, None])
        if len(coords) >= 2 and coords[0] is not None and coords[1] is not None:
            quake_rows.append({
                "place": props.get("place", "Unknown"),
                "magnitude": safe_float(props.get("mag")),
                "time_utc": datetime.fromtimestamp(props["time"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if props.get("time") else "—",
                "lon": coords[0], "lat": coords[1],
                "url": props.get("url", ""),
            })
    if quake_rows:
        quakes = pd.DataFrame(quake_rows)
        st.caption(f"{len(quakes)} earthquakes in the USGS all-day feed. Magnitude and location are preliminary and may be revised.")
        st.dataframe(quakes[["magnitude", "place", "time_utc", "url"]].head(30),
                     use_container_width=True, hide_index=True,
                     column_config={"url": st.column_config.LinkColumn("USGS details")})
        qlayer = pdk.Layer("ScatterplotLayer", data=quakes, get_position="[lon, lat]",
                           get_fill_color=[90, 100, 210, 180], get_radius=25000,
                           pickable=True, opacity=0.7)
        qview = pdk.ViewState(latitude=15, longitude=0, zoom=0, pitch=0)
        st.pydeck_chart(pdk.Deck(layers=[qlayer], initial_view_state=qview,
                                 tooltip={"text": "{place}\\nMagnitude: {magnitude}"}))
    else:
        st.info("The USGS feed returned no earthquake features.")
except requests.RequestException as exc:
    st.error(f"Could not load USGS earthquake feed: {exc}")

st.markdown("---")
st.caption("Sources: Open-Meteo Forecast API and Flood API · USGS Earthquake GeoJSON. "
           "Risk bands are simple screening heuristics and are not calibrated, location-specific warnings.")
st.caption("OpenClimateAlert v0.1 · AGPL-3.0")
