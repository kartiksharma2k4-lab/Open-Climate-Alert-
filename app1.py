from datetime import datetime, timezone
import pandas as pd
import pydeck as pdk
import requests
import streamlit as st

st.set_page_config(
    page_title="OpenClimateAlert | 3D Global Threat & Climate Globe",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- TACTICAL DARK COMMAND-CENTER STYLING ---
st.markdown(
    """
    <style>
    .stApp {
        background-color: #05080f;
        color: #e2e8f0;
    }
    .command-header {
        background: linear-gradient(90deg, #0b111e 0%, #151f33 100%);
        border: 1px solid #1e293b;
        border-left: 4px solid #ef4444;
        padding: 14px 20px;
        border-radius: 6px;
        margin-bottom: 12px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
    }
    .live-badge {
        display: inline-block;
        background-color: rgba(239, 68, 68, 0.2);
        color: #f87171;
        border: 1px solid #ef4444;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.08em;
        animation: pulse 1.6s infinite;
    }
    @keyframes pulse {
        0% { opacity: 1; }
        50% { opacity: 0.4; }
        100% { opacity: 1; }
    }
    .ticker-box {
        background-color: #190b0f;
        border: 1px solid #7f1d1d;
        color: #fca5a5;
        padding: 10px 16px;
        border-radius: 6px;
        font-family: monospace;
        font-size: 13px;
        margin-bottom: 14px;
    }
    .metric-card {
        background-color: #0b111e;
        border: 1px solid #1e293b;
        border-radius: 8px;
        padding: 14px;
        text-align: center;
    }
    .brief-card {
        background-color: #0b111e;
        border: 1px solid #1e293b;
        border-left: 3px solid #38bdf8;
        padding: 12px 16px;
        border-radius: 6px;
        margin-bottom: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- DEFAULT MONITORED ASSETS / HUBS ---
DEFAULT_HUBS = [
    {"name": "New Delhi (NCR Hub)", "lat": 28.6139, "lon": 77.2090, "sector": "Logistics / Grid"},
    {"name": "Mumbai (JNPT Port)", "lat": 19.0760, "lon": 72.8777, "sector": "Maritime / Agri-Export"},
    {"name": "Bhadla Solar Park (Rajasthan)", "lat": 27.5396, "lon": 71.9163, "sector": "Solar Generation"},
    {"name": "Chennai (Coromandel Coast)", "lat": 13.0827, "lon": 80.2707, "sector": "Port / Manufacturing"},
    {"name": "Guwahati (Brahmaputra Basin)", "lat": 26.1445, "lon": 91.7362, "sector": "Flood Corridor"},
    {"name": "Tokyo (Kanto Grid)", "lat": 35.6762, "lon": 139.6503, "sector": "Seismic / Industrial"},
    {"name": "Miami (Atlantic Hub)", "lat": 25.7617, "lon": -80.1918, "sector": "Coastal / Logistics"},
]

if "custom_hubs" not in st.session_state:
    st.session_state.custom_hubs = []


# --- DATA FETCHERS (100% FREE OPEN APIs, NO KEYS) ---
@st.cache_data(ttl=300)
def fetch_rainviewer_path():
    try:
        r = requests.get("https://api.rainviewer.com/public/weather-maps.json", timeout=8)
        r.raise_for_status()
        past = r.json().get("radar", {}).get("past", [])
        if past:
            return past[-1]["path"]
    except Exception:
        pass
    return None


@st.cache_data(ttl=300)
def fetch_global_earthquakes():
    url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"
    events = []
    try:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        features = r.json().get("features", [])
        for feat in features[:45]:
            props = feat.get("properties", {})
            coords = feat.get("geometry", {}).get("coordinates", [0, 0, 0])
            mag = float(props.get("mag") or 0)
            place = props.get("place") or "Unknown Seismic Zone"
            ts_ms = props.get("time") or 0
            event_time = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

            if mag >= 6.0:
                severity = "CRITICAL"
            elif mag >= 5.2:
                severity = "HIGH"
            else:
                severity = "MODERATE"

            events.append({
                "name": f"M{mag:.1f} Quake — {place}",
                "type": "SEISMIC",
                "sector": "Tectonic / Infrastructure",
                "lat": float(coords[1]),
                "lon": float(coords[0]),
                "severity": severity,
                "metric_summary": f"Magnitude {mag:.1f} | Depth {coords[2]:.1f} km",
                "updated": event_time,
            })
    except Exception:
        pass
    return events


@st.cache_data(ttl=300)
def fetch_hub_telemetry(hubs):
    rows = []
    for hub in hubs:
        lat, lon = hub["lat"], hub["lon"]
        temp_c, feels_c, wind_kmh, rain_24h, river_m3s = 0.0, 0.0, 0.0, 0.0, 0.0
        updated_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

        try:
            w_url = (
                f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                "&current=temperature_2m,apparent_temperature,wind_speed_10m"
                "&daily=precipitation_sum&timezone=UTC&forecast_days=1"
            )
            wr = requests.get(w_url, timeout=8).json()
            curr = wr.get("current", {})
            daily = wr.get("daily", {})
            temp_c = float(curr.get("temperature_2m", 0.0))
            feels_c = float(curr.get("apparent_temperature", temp_c))
            wind_kmh = float(curr.get("wind_speed_10m", 0.0))
            rain_list = daily.get("precipitation_sum", [0.0])
            rain_24h = float(rain_list[0] if rain_list and rain_list[0] is not None else 0.0)
            updated_str = curr.get("time", updated_str)
        except Exception:
            pass

        try:
            f_url = (
                f"https://flood-api.open-meteo.com/v1/flood?latitude={lat}&longitude={lon}"
                "&daily=river_discharge&forecast_days=1"
            )
            fr = requests.get(f_url, timeout=8).json()
            dis_list = fr.get("daily", {}).get("river_discharge", [0.0])
            river_m3s = float(dis_list[0] if dis_list and dis_list[0] is not None else 0.0)
        except Exception:
            pass

        if feels_c >= 45 or rain_24h >= 120 or wind_kmh >= 85 or river_m3s >= 2500:
            severity = "CRITICAL"
        elif feels_c >= 40 or rain_24h >= 65 or wind_kmh >= 60 or river_m3s >= 1200:
            severity = "HIGH"
        elif feels_c >= 35 or rain_24h >= 25 or wind_kmh >= 40 or river_m3s >= 500:
            severity = "MODERATE"
        else:
            severity = "LOW"

        rows.append({
            "name": hub["name"],
            "type": "WEATHER / FLOOD",
            "sector": hub["sector"],
            "lat": lat,
            "lon": lon,
            "severity": severity,
            "metric_summary": f"{temp_c:.1f}°C | Rain {rain_24h:.1f}mm | Wind {wind_kmh:.0f}km/h | River {river_m3s:.0f}m³/s",
            "updated": updated_str,
        })
    return rows


# --- SIDEBAR CONTROLS ---
with st.sidebar:
    st.markdown("### 🛰️ TACTICAL CONTROLS")
    map_mode = st.radio("Map Projection", ["3D Interactive Globe", "2D Tactical Map"], horizontal=True)
    lang = st.radio("Briefing Language / भाषा", ["English", "हिंदी (Hindi)"], horizontal=True)
    show_radar = st.toggle("Live Storm & Rain Radar (2D Mode)", value=True)
    show_quakes = st.toggle("Live Global Seismic Feed (USGS M4.5+)", value=True)
    severity_filter = st.multiselect(
        "Filter Threat Levels",
        ["CRITICAL", "HIGH", "MODERATE", "LOW"],
        default=["CRITICAL", "HIGH", "MODERATE", "LOW"],
    )

    st.divider()
    st.markdown("### 📍 Add Custom Asset / City")
    with st.form("add_hub_form", clear_on_submit=True):
        c_name = st.text_input("Asset Name", placeholder="e.g., Mundra Port / Kamuthi Solar")
        c_lat = st.number_input("Latitude", value=22.8395, format="%.4f")
        c_lon = st.number_input("Longitude", value=69.7213, format="%.4f")
        c_sec = st.text_input("Sector", value="Enterprise Asset")
        if st.form_submit_button("Add to Radar"):
            if c_name.strip():
                st.session_state.custom_hubs.append(
                    {"name": c_name.strip(), "lat": c_lat, "lon": c_lon, "sector": c_sec.strip()}
                )
                st.rerun()

    if st.button("🔄 Force Refresh Telemetry", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.caption("Informational awareness only — not an official government emergency warning system.")


# --- LOAD & MERGE LIVE TELEMETRY ---
all_hubs = DEFAULT_HUBS + st.session_state.custom_hubs
hub_events = fetch_hub_telemetry(all_hubs)
quake_events = fetch_global_earthquakes() if show_quakes else []
all_events = hub_events + quake_events

df = pd.DataFrame(all_events)
df = df[df["severity"].isin(severity_filter)].copy()

COLOR_MAP = {
    "CRITICAL": [239, 68, 68, 240],
    "HIGH": [249, 115, 22, 230],
    "MODERATE": [234, 179, 8, 220],
    "LOW": [16, 185, 129, 200],
}
RING_COLOR_MAP = {
    "CRITICAL": [239, 68, 68, 75],
    "HIGH": [249, 115, 22, 65],
    "MODERATE": [234, 179, 8, 55],
    "LOW": [16, 185, 129, 30],
}
CORE_RADIUS = {"CRITICAL": 155000, "HIGH": 115000, "MODERATE": 85000, "LOW": 60000}
PULSE_RADIUS = {"CRITICAL": 540000, "HIGH": 390000, "MODERATE": 260000, "LOW": 120000}

df["color"] = df["severity"].map(COLOR_MAP)
df["ring_color"] = df["severity"].map(RING_COLOR_MAP)
df["core_radius"] = df["severity"].map(CORE_RADIUS)
df["pulse_radius"] = df["severity"].map(PULSE_RADIUS)


# --- TOP COMMAND HEADER ---
utc_now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
st.markdown(
    f"""
    <div class="command-header">
        <div>
            <span class="live-badge">● LIVE TELEMETRY</span>
            <h2 style="margin:4px 0 0 0; color:#f8fafc;">🛰️ OpenClimateAlert v0.2 — Global Threat Globe</h2>
        </div>
        <div style="text-align:right; font-family:monospace; color:#94a3b8; font-size:13px;">
            SYS-TIME: {utc_now}<br>
            FEEDS: OPEN-METEO • USGS SEISMIC • RAINVIEWER
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# --- LIVE BREAKING TICKER ---
alerts_df = df[df["severity"].isin(["CRITICAL", "HIGH", "MODERATE"])]
if not alerts_df.empty:
    top_alerts = "  ///  ".join(
        [f"[{r['severity']}] {r['name']} ({r['metric_summary']})" for _, r in alerts_df.head(5).iterrows()]
    )
    st.markdown(f'<div class="ticker-box">🚨 ACTIVE SIGNALS: {top_alerts}</div>', unsafe_allow_html=True)


# --- KPI COUNTERS ---
c1, c2, c3, c4 = st.columns(4)
crit_count = int((df["severity"] == "CRITICAL").sum())
high_count = int((df["severity"] == "HIGH").sum())
mod_count = int((df["severity"] == "MODERATE").sum())
low_count = int((df["severity"] == "LOW").sum())

c1.markdown(
    f'<div class="metric-card"><div style="color:#f87171;font-size:12px;font-weight:700;">CRITICAL ALERTS</div><div style="color:#ef4444;font-size:28px;font-weight:800;">{crit_count}</div></div>',
    unsafe_allow_html=True,
)
c2.markdown(
    f'<div class="metric-card"><div style="color:#fb923c;font-size:12px;font-weight:700;">HIGH RISK</div><div style="color:#f97316;font-size:28px;font-weight:800;">{high_count}</div></div>',
    unsafe_allow_html=True,
)
c3.markdown(
    f'<div class="metric-card"><div style="color:#facc15;font-size:12px;font-weight:700;">MODERATE WATCH</div><div style="color:#eab308;font-size:28px;font-weight:800;">{mod_count}</div></div>',
    unsafe_allow_html=True,
)
c4.markdown(
    f'<div class="metric-card"><div style="color:#34d399;font-size:12px;font-weight:700;">NOMINAL / LOW</div><div style="color:#10b981;font-size:28px;font-weight:800;">{low_count}</div></div>',
    unsafe_allow_html=True,
)

st.write("")


# --- 3D GLOBE / TACTICAL RADAR MAP ---
COUNTRIES_GEOJSON = "https://d2ad6b4ur7yvpq.cloudfront.net/naturalearth-3.3.0/ne_110m_admin_0_countries.geojson"

base_layers = [
    pdk.Layer(
        "GeoJsonLayer",
        data=COUNTRIES_GEOJSON,
        stroked=True,
        filled=True,
        get_fill_color=[17, 27, 46, 220],
        get_line_color=[56, 189, 248, 95],
        line_width_min_pixels=1,
    )
]

radar_layers = []
if map_mode == "2D Tactical Map" and show_radar:
    rv_path = fetch_rainviewer_path()
    if rv_path:
        radar_layers.append(
            pdk.Layer(
                "TileLayer",
                data=f"https://tilecache.rainviewer.com{rv_path}/256/{{z}}/{{x}}/{{y}}/2/1_1.png",
                min_zoom=0,
                max_zoom=12,
                tile_size=256,
                opacity=0.55,
            )
        )

beacon_layers = [
    pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position="[lon, lat]",
        get_fill_color="ring_color",
        get_line_color="color",
        get_radius="pulse_radius",
        stroked=True,
        line_width_min_pixels=1.5,
        pickable=False,
    ),
    pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position="[lon, lat]",
        get_fill_color="color",
        get_line_color=[255, 255, 255, 220],
        get_radius="core_radius",
        stroked=True,
        line_width_min_pixels=1,
        pickable=True,
    ),
]

tooltip_cfg = {
    "html": "<b>{name}</b><br/>Level: <b>{severity}</b> ({type})<br/>{metric_summary}<br/><i>{updated}</i>",
    "style": {"backgroundColor": "#0f172a", "color": "#f8fafc", "border": "1px solid #ef4444"},
}

if map_mode == "3D Interactive Globe":
    view = pdk.View(type="_GlobeView", controller=True, width="100%", height=540)
    deck = pdk.Deck(
        views=[view],
        initial_view_state=pdk.ViewState(latitude=22.5, longitude=78.5, zoom=1.35),
        layers=base_layers + beacon_layers,
        parameters={"cull": True},
        tooltip=tooltip_cfg,
    )
else:
    deck = pdk.Deck(
        map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
        initial_view_state=pdk.ViewState(latitude=22.5, longitude=78.5, zoom=2.3, pitch=20),
        layers=radar_layers + beacon_layers,
        tooltip=tooltip_cfg,
    )

st.pydeck_chart(deck, use_container_width=True, height=540)


# --- BOTTOM SPLIT: INTELLIGENCE FEED & BILINGUAL BRIEFS ---
left_col, right_col = st.columns([1.4, 1])

with left_col:
    st.subheader("📡 Live Telemetry Matrix")
    st.dataframe(
        df[["severity", "type", "name", "metric_summary", "updated"]].rename(
            columns={
                "severity": "Risk",
                "type": "Feed",
                "name": "Location / Event",
                "metric_summary": "Live Readings",
                "updated": "Timestamp",
            }
        ),
        use_container_width=True,
        hide_index=True,
        height=320,
    )

with right_col:
    if lang == "English":
        st.subheader("🧠 AI Situation Brief")
        if alerts_df.empty:
            st.markdown(
                '<div class="brief-card"><b>ALL CLEAR:</b> Monitored hubs are currently operating within normal weather and hydrological thresholds.</div>',
                unsafe_allow_html=True,
            )
        else:
            for _, row in alerts_df.head(5).iterrows():
                b_color = "#ef4444" if row["severity"] == "CRITICAL" else "#f97316"
                st.markdown(
                    f"""
                    <div class="brief-card" style="border-left-color:{b_color};">
                        <b>[{row['severity']}] {row['name']}</b><br/>
                        <span style="font-size:13px; color:#cbd5e1;">{row['metric_summary']} — Sector: {row['sector']}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
    else:
        st.subheader("🧠 एआई स्थिति रिपोर्ट (Hindi Brief)")
        if alerts_df.empty:
            st.markdown(
                '<div class="brief-card"><b>सामान्य स्थिति:</b> सभी निगरानी केंद्रों पर मौसम और जल स्तर सामान्य सीमा के भीतर हैं।</div>',
                unsafe_allow_html=True,
            )
        else:
            for _, row in alerts_df.head(5).iterrows():
                b_color = "#ef4444" if row["severity"] == "CRITICAL" else "#f97316"
                st.markdown(
                    f"""
                    <div class="brief-card" style="border-left-color:{b_color};">
                        <b>[{row['severity']}] {row['name']}</b><br/>
                        <span style="font-size:13px; color:#cbd5e1;">ताज़ा स्थिति: {row['metric_summary']} — क्षेत्र: {row['sector']}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
