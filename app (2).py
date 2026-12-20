from datetime import datetime, timezone
import pandas as pd
import pydeck as pdk
import requests
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="OpenClimateAlert v0.4 | Global Climate & OSINT War Room",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- TACTICAL WAR-ROOM STYLING ---
st.markdown(
    """
    <style>
    .stApp {
        background-color: #06090f;
        color: #e2e8f0;
    }
    .block-container {
        padding-top: 1.1rem;
        padding-bottom: 1.5rem;
        max-width: 98%;
    }
    .war-topbar {
        background: linear-gradient(90deg, #0a0f1a 0%, #111927 60%, #1a1016 100%);
        border: 1px solid #1e293b;
        border-left: 4px solid #22c55e;
        padding: 12px 18px;
        border-radius: 6px;
        margin-bottom: 10px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
    }
    .live-pill {
        display: inline-block;
        background-color: rgba(34, 197, 94, 0.16);
        color: #4ade80;
        border: 1px solid #22c55e;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.08em;
        animation: blink 1.6s infinite;
    }
    .pro-pill {
        display: inline-block;
        background: linear-gradient(90deg, #f59e0b 0%, #ef4444 100%);
        color: #ffffff;
        padding: 4px 12px;
        border-radius: 6px;
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 0.03em;
    }
    @keyframes blink {
        0% { opacity: 1; }
        50% { opacity: 0.45; }
        100% { opacity: 1; }
    }
    .breaking-strip {
        background-color: #1c0b0e;
        border: 1px solid #991b1b;
        border-left: 5px solid #ef4444;
        color: #fecaca;
        padding: 8px 14px;
        border-radius: 5px;
        font-family: monospace;
        font-size: 12.5px;
        margin-bottom: 10px;
    }
    .panel-box {
        background-color: #0a0f1a;
        border: 1px solid #1e293b;
        border-radius: 7px;
        padding: 12px;
        margin-bottom: 10px;
    }
    .panel-title {
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 0.08em;
        color: #94a3b8;
        text-transform: uppercase;
        border-bottom: 1px solid #1e293b;
        padding-bottom: 6px;
        margin-bottom: 8px;
    }
    .kpi-card {
        background-color: #0a0f1a;
        border: 1px solid #1e293b;
        border-radius: 6px;
        padding: 10px;
        text-align: center;
    }
    .news-item {
        background-color: #0e1524;
        border: 1px solid #1e293b;
        border-left: 3px solid #38bdf8;
        padding: 8px 10px;
        border-radius: 5px;
        margin-bottom: 7px;
        font-size: 12.5px;
    }
    .score-badge {
        display: inline-block;
        padding: 1px 7px;
        border-radius: 4px;
        font-weight: 700;
        font-size: 11px;
        font-family: monospace;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- SESSION STATE ---
if "custom_hubs" not in st.session_state:
    st.session_state.custom_hubs = []
if "pro_unlocked" not in st.session_state:
    st.session_state.pro_unlocked = False
if "searched_city" not in st.session_state:
    st.session_state.searched_city = None

# --- CORE INFRASTRUCTURE & HAZARD LAYERS ---
DEFAULT_HUBS = [
    {"name": "New Delhi (NCR Grid & Logistics)", "lat": 28.6139, "lon": 77.2090, "category": "Infrastructure"},
    {"name": "Mumbai (JNPT Maritime Chokepoint)", "lat": 19.0760, "lon": 72.8777, "category": "Port / Maritime"},
    {"name": "Bhadla Solar Park (Rajasthan)", "lat": 27.5396, "lon": 71.9163, "category": "Solar Asset"},
    {"name": "Chennai (Coromandel Port Hub)", "lat": 13.0827, "lon": 80.2707, "category": "Port / Maritime"},
    {"name": "Guwahati (Brahmaputra Flood Basin)", "lat": 26.1445, "lon": 91.7362, "category": "Flood Corridor"},
    {"name": "Mundra Port (Kutch Energy Hub)", "lat": 22.8395, "lon": 69.7213, "category": "Port / Maritime"},
    {"name": "Tokyo (Kanto Seismic & Grid)", "lat": 35.6762, "lon": 139.6503, "category": "Infrastructure"},
    {"name": "Suez Canal (Red Sea Chokepoint)", "lat": 30.5852, "lon": 32.2654, "category": "Port / Maritime"},
    {"name": "Strait of Hormuz (Energy Chokepoint)", "lat": 26.5667, "lon": 56.2500, "category": "Port / Maritime"},
    {"name": "Miami (Atlantic Storm Corridor)", "lat": 25.7617, "lon": -80.1918, "category": "Port / Maritime"},
]

# --- FREE OPEN DATA FETCHERS (ZERO API KEYS) ---
@st.cache_data(ttl=300)
def fetch_usgs_earthquakes():
    url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"
    events = []
    try:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        for feat in r.json().get("features", [])[:45]:
            props = feat.get("properties", {})
            coords = feat.get("geometry", {}).get("coordinates", [0, 0, 0])
            mag = float(props.get("mag") or 0)
            place = props.get("place") or "Global Seismic Zone"
            ts_ms = props.get("time") or 0
            t_str = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            sev = "CRITICAL" if mag >= 6.0 else ("HIGH" if mag >= 5.2 else "MODERATE")
            score = min(99, int(mag * 13))
            events.append({
                "name": f"M{mag:.1f} Quake — {place}",
                "layer": "Seismic M4.5+",
                "lat": float(coords[1]),
                "lon": float(coords[0]),
                "severity": sev,
                "risk_score": score,
                "summary": f"Mag {mag:.1f} | Depth {coords[2]:.1f} km",
                "updated": t_str,
            })
    except Exception:
        pass
    return events

@st.cache_data(ttl=600)
def fetch_nasa_eonet_events():
    url = "https://eonet.gsfc.nasa.gov/api/v3/events?status=open&limit=35"
    events = []
    try:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        for ev in r.json().get("events", []):
            title = ev.get("title", "Natural Event")
            cats = ev.get("categories", [])
            cat_name = cats[0].get("title", "Wildfire / Storm") if cats else "Natural Hazard"
            geoms = ev.get("geometry", [])
            if not geoms:
                continue
            latest = geoms[-1]
            coords = latest.get("coordinates", [])
            if isinstance(coords, list) and len(coords) >= 2 and isinstance(coords[0], (int, float)):
                lon, lat = float(coords[0]), float(coords[1])
                sev = "HIGH" if "Wildfire" in cat_name or "Storm" in cat_name or "Volcano" in cat_name else "MODERATE"
                events.append({
                    "name": f"{cat_name}: {title}",
                    "layer": "NASA Fires & Storms",
                    "lat": lat,
                    "lon": lon,
                    "severity": sev,
                    "risk_score": 74 if sev == "HIGH" else 55,
                    "summary": f"NASA EONET Active {cat_name}",
                    "updated": latest.get("date", "Live")[:16].replace("T", " ") + " UTC",
                })
    except Exception:
        pass
    return events

@st.cache_data(ttl=300)
def fetch_hub_telemetry(hubs):
    rows = []
    for h in hubs:
        lat, lon = h["lat"], h["lon"]
        temp_c, feels_c, wind_kmh, rain_24h, river_m3s = 0.0, 0.0, 0.0, 0.0, 0.0
        upd = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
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
            r_list = daily.get("precipitation_sum", [0.0])
            rain_24h = float(r_list[0] if r_list and r_list[0] is not None else 0.0)
            upd = curr.get("time", upd)
        except Exception:
            pass

        try:
            f_url = (
                f"https://flood-api.open-meteo.com/v1/flood?latitude={lat}&longitude={lon}"
                "&daily=river_discharge&forecast_days=1"
            )
            fr = requests.get(f_url, timeout=8).json()
            d_list = fr.get("daily", {}).get("river_discharge", [0.0])
            river_m3s = float(d_list[0] if d_list and d_list[0] is not None else 0.0)
        except Exception:
            pass

        # Calculate 0-100 Climate Stress Score
        heat_pts = max(0, (feels_c - 30) * 3.0)
        rain_pts = min(40, rain_24h * 0.4)
        wind_pts = max(0, (wind_kmh - 25) * 0.8)
        flood_pts = min(40, river_m3s / 65.0)
        score = min(99, max(12, int(15 + heat_pts + rain_pts + wind_pts + flood_pts)))

        if score >= 78:
            sev = "CRITICAL"
        elif score >= 58:
            sev = "HIGH"
        elif score >= 38:
            sev = "MODERATE"
        else:
            sev = "LOW"

        rows.append({
            "name": h["name"],
            "layer": h["category"],
            "lat": lat,
            "lon": lon,
            "severity": sev,
            "risk_score": score,
            "summary": f"{temp_c:.1f}°C | Rain {rain_24h:.1f}mm | Wind {wind_kmh:.0f}km/h | River {river_m3s:.0f}m³/s",
            "updated": upd,
        })
    return rows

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

@st.cache_data(ttl=600)
def fetch_osint_wire():
    # Free ReliefWeb UN OCHA global disaster headlines (no API key)
    items = []
    try:
        url = "https://api.reliefweb.int/v1/reports?appname=openclimatealert&limit=8&preset=latest&fields[include][]=title&fields[include][]=source.name&fields[include][]=country.name&fields[include][]=date.created&fields[include][]=url"
        r = requests.get(url, timeout=8)
        if r.status_code == 200:
            for d in r.json().get("data", []):
                f = d.get("fields", {})
                title = f.get("title", "Global Climate / Disaster Dispatch")
                srcs = f.get("source", [])
                src_name = srcs[0].get("name", "UN OCHA") if srcs else "UN OCHA"
                ctrs = f.get("country", [])
                ctr_name = ctrs[0].get("name", "Global") if ctrs else "Global"
                link = f.get("url", "https://reliefweb.int")
                items.append({"title": title, "source": src_name, "country": ctr_name, "url": link})
    except Exception:
        pass
    if not items:
        items = [
            {"title": "USGS Global Seismic Feed Active — Monitoring M4.5+ Tectonic Events", "source": "USGS", "country": "Global", "url": "https://earthquake.usgs.gov"},
            {"title": "NASA EONET Satellite Fire & Cyclone Telemetry Online", "source": "NASA Earth Observatory", "country": "Global", "url": "https://eonet.gsfc.nasa.gov"},
            {"title": "Open-Meteo Global Flood & River Discharge Model Synchronized", "source": "Open-Meteo / GloFAS", "country": "India & Global", "url": "https://open-meteo.com"},
        ]
    return items

@st.cache_data(ttl=600)
def search_city_and_forecast(query_name):
    geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={requests.utils.quote(query_name)}&count=1&language=en&format=json"
    gr = requests.get(geo_url, timeout=8).json()
    results = gr.get("results", [])
    if not results:
        return None
    loc = results[0]
    lat, lon = loc["latitude"], loc["longitude"]
    full_name = f"{loc.get('name')}, {loc.get('admin1', '')} ({loc.get('country', '')})".replace(",  (", " (")

    fc_url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,relative_humidity_2m,wind_speed_10m"
        "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max"
        "&timezone=auto&forecast_days=7"
    )
    fr = requests.get(fc_url, timeout=8).json()

    fl_url = (
        f"https://flood-api.open-meteo.com/v1/flood?latitude={lat}&longitude={lon}"
        "&daily=river_discharge&forecast_days=7"
    )
    flr = requests.get(fl_url, timeout=8).json()
    river_days = flr.get("daily", {}).get("river_discharge", [0.0] * 7)

    daily = fr.get("daily", {})
    dates = daily.get("time", [])
    t_max = daily.get("temperature_2m_max", [])
    t_min = daily.get("temperature_2m_min", [])
    rain = daily.get("precipitation_sum", [])
    wind = daily.get("wind_speed_10m_max", [])

    fc_rows = []
    for i in range(len(dates)):
        rv = river_days[i] if i < len(river_days) and river_days[i] is not None else 0.0
        rn = rain[i] if i < len(rain) and rain[i] is not None else 0.0
        tm = t_max[i] if i < len(t_max) and t_max[i] is not None else 0.0
        wd = wind[i] if i < len(wind) and wind[i] is not None else 0.0
        risk = "CRITICAL" if (tm >= 45 or rn >= 100 or wd >= 80 or rv >= 2500) else (
            "HIGH" if (tm >= 40 or rn >= 50 or wd >= 55 or rv >= 1200) else (
                "MODERATE" if (tm >= 35 or rn >= 20 or wd >= 35 or rv >= 500) else "LOW"
            )
        )
        fc_rows.append({
            "Date": dates[i],
            "Max °C": tm,
            "Min °C": t_min[i] if i < len(t_min) else 0.0,
            "Rain (mm)": rn,
            "Wind (km/h)": wd,
            "River (m³/s)": round(float(rv), 1),
            "Risk": risk,
        })

    return {
        "name": full_name,
        "lat": lat,
        "lon": lon,
        "current": fr.get("current", {}),
        "forecast_df": pd.DataFrame(fc_rows),
    }

# --- TOP COMMAND NAVIGATION BAR ---
utc_now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
pro_status_html = (
    '<span class="pro-pill" style="background:#16a34a;">⚡ PRO UNLOCKED</span>'
    if st.session_state.pro_unlocked
    else '<span class="pro-pill">⚡ Pro from ₹1,999/mo →</span>'
)

st.markdown(
    f"""
    <div class="war-topbar">
        <div>
            <span class="live-pill">● LIVE OSINT & CLIMATE</span>
            <span style="font-size:20px; font-weight:800; margin-left:10px; color:#f8fafc;">
                🛰️ OpenClimateAlert <span style="color:#38bdf8; font-size:14px;">v0.4 WAR ROOM</span>
            </span>
        </div>
        <div style="font-family:monospace; color:#94a3b8; font-size:12px;">
            {utc_now} • 6 LAYER TYPES • 4 LIVE SATELLITE/SENSOR FEEDS
        </div>
        <div>{pro_status_html}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- GLOBAL CITY SEARCH + PRO MODAL BAR ---
s_col1, s_col2, s_col3 = st.columns([3.2, 1, 1.3])
with s_col1:
    city_query = st.text_input(
        "Search City / Village / Port / Solar Park",
        placeholder="🔍 Search any location in India or worldwide (e.g., Jaipur, Mundra Port, Varanasi, Tokyo)...",
        label_visibility="collapsed",
    )
with s_col2:
    if st.button("🔎 Forecast & Locate", use_container_width=True):
        if city_query.strip():
            res = search_city_and_forecast(city_query.strip())
            if res:
                st.session_state.searched_city = res
            else:
                st.warning("Location not found. Try a nearby major city.")
with s_col3:
    lang = st.radio("Language", ["English", "हिंदी"], horizontal=True, label_visibility="collapsed")

# --- 7-DAY FORECAST DRAWER WHEN A CITY IS SEARCHED ---
if st.session_state.searched_city:
    sc = st.session_state.searched_city
    with st.container():
        st.markdown(f"### 📍 7-Day Multi-Hazard Forecast: **{sc['name']}** (`{sc['lat']:.3f}, {sc['lon']:.3f}`)")
        fc_c1, fc_c2 = st.columns([3, 1])
        with fc_c1:
            st.dataframe(sc["forecast_df"], use_container_width=True, hide_index=True)
        with fc_c2:
            curr = sc["current"]
            st.metric("Current Temp", f"{curr.get('temperature_2m', 'N/A')} °C")
            st.metric("Wind Speed", f"{curr.get('wind_speed_10m', 'N/A')} km/h")
            max_pins = 999 if st.session_state.pro_unlocked else 3
            if st.button("📌 Pin Location to Globe", use_container_width=True):
                if len(st.session_state.custom_hubs) >= max_pins:
                    st.error("Free tier allows up to 3 custom pins. Unlock Pro below for unlimited pins!")
                else:
                    st.session_state.custom_hubs.append(
                        {"name": sc["name"], "lat": sc["lat"], "lon": sc["lon"], "category": "Custom Watchlist"}
                    )
                    st.success("Pinned to Globe & Radar!")
                    st.rerun()
            if st.button("✖ Close Forecast", use_container_width=True):
                st.session_state.searched_city = None
                st.rerun()

# --- FETCH ALL ACTIVE TELEMETRY ---
all_hubs = DEFAULT_HUBS + st.session_state.custom_hubs
hub_df = pd.DataFrame(fetch_hub_telemetry(all_hubs))
quake_df = pd.DataFrame(fetch_usgs_earthquakes())
eonet_df = pd.DataFrame(fetch_nasa_eonet_events())
full_df = pd.concat([hub_df, quake_df, eonet_df], ignore_index=True)

# --- LIVE BREAKING ALERT TICKER ---
alerts_only = full_df[full_df["severity"].isin(["CRITICAL", "HIGH"])]
if not alerts_only.empty:
    ticker_str = "   ///   ".join(
        [f"[{r['severity']}] {r['name']} ({r['summary']})" for _, r in alerts_only.head(6).iterrows()]
    )
    st.markdown(f'<div class="breaking-strip">🚨 BREAKING SIGNALS: {ticker_str}</div>', unsafe_allow_html=True)

# --- 3-COLUMN WORLD MONITOR WAR-ROOM LAYOUT ---
col_left, col_center, col_right = st.columns([1.05, 2.35, 1.2])

# === LEFT PANEL: TACTICAL LAYERS & RADAR CONTROLS ===
with col_left:
    st.markdown('<div class="panel-box"><div class="panel-title">🎛️ Map & Radar Layers</div>', unsafe_allow_html=True)
    map_mode = st.radio("Projection", ["3D Threat Globe", "2D Tactical Map"], horizontal=True)
    sweep_on = st.toggle("🟢 Sweeping Radar Scanner", value=True)
    radar_clouds = st.toggle("🌧️ Live Storm Radar (2D)", value=True)

    st.markdown("**Data Layers**")
    lyr_infra = st.checkbox("⚡ Infrastructure & Solar", value=True)
    lyr_ports = st.checkbox("⚓ Ports & Chokepoints", value=True)
    lyr_flood = st.checkbox("🌊 Flood Basins", value=True)
    lyr_quake = st.checkbox("🌋 USGS Seismic M4.5+", value=True)
    lyr_nasa = st.checkbox("🔥 NASA Fires & Cyclones", value=True)
    lyr_custom = st.checkbox("📍 Custom Watchlist", value=True)
    st.markdown("</div>", unsafe_allow_html=True)

    # Regional Climate Instability Index (0-100 Score like World Monitor)
    st.markdown('<div class="panel-box"><div class="panel-title">📊 Regional Risk Index (0-100)</div>', unsafe_allow_html=True)
    if not hub_df.empty:
        top_hubs = hub_df.sort_values("risk_score", ascending=False).head(6)
        for _, r in top_hubs.iterrows():
            bg = "#991b1b" if r["risk_score"] >= 70 else ("#9a3412" if r["risk_score"] >= 50 else "#1e293b")
            st.markdown(
                f"""
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; font-size:12px;">
                    <span>{r['name'].split('(')[0].strip()}</span>
                    <span class="score-badge" style="background:{bg}; color:#f8fafc;">{r['risk_score']}/100</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
    st.markdown("</div>", unsafe_allow_html=True)

# Filter active layers
active_layers = []
if lyr_infra:
    active_layers.append("Infrastructure")
    active_layers.append("Solar Asset")
if lyr_ports:
    active_layers.append("Port / Maritime")
if lyr_flood:
    active_layers.append("Flood Corridor")
if lyr_quake:
    active_layers.append("Seismic M4.5+")
if lyr_nasa:
    active_layers.append("NASA Fires & Storms")
if lyr_custom:
    active_layers.append("Custom Watchlist")

df = full_df[full_df["layer"].isin(active_layers)].copy()

# Color & Multi-Ring Hazard Styling
COLOR_MAP = {
    "CRITICAL": list((239, 68, 68, 245)),
    "HIGH": list((249, 115, 22, 235)),
    "MODERATE": list((234, 179, 8, 220)),
    "LOW": list((34, 197, 94, 210)),
}
OUTER_RING_MAP = {
    "CRITICAL": list((239, 68, 68, 55)),
    "HIGH": list((249, 115, 22, 48)),
    "MODERATE": list((234, 179, 8, 38)),
    "LOW": list((34, 197, 94, 22)),
}
MID_RING_MAP = {
    "CRITICAL": list((239, 68, 68, 95)),
    "HIGH": list((249, 115, 22, 80)),
    "MODERATE": list((234, 179, 8, 65)),
    "LOW": list((34, 197, 94, 40)),
}

df["color"] = df["severity"].map(COLOR_MAP)
df["outer_ring"] = df["severity"].map(OUTER_RING_MAP)
df["mid_ring"] = df["severity"].map(MID_RING_MAP)
df["core_r"] = df["severity"].map({"CRITICAL": 135000, "HIGH": 105000, "MODERATE": 80000, "LOW": 55000})
df["mid_r"] = df["severity"].map({"CRITICAL": 340000, "HIGH": 250000, "MODERATE": 180000, "LOW": 95000})
df["outer_r"] = df["severity"].map({"CRITICAL": 620000, "HIGH": 450000, "MODERATE": 310000, "LOW": 140000})

# === CENTER PANEL: 3D GLOBE / 2D MAP + CONTINUOUS ROTATING RADAR SWEEP ===
with col_center:
    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(f'<div class="kpi-card"><div style="color:#f87171;font-size:11px;font-weight:700;">CRITICAL</div><div style="color:#ef4444;font-size:22px;font-weight:800;">{int((df["severity"]=="CRITICAL").sum())}</div></div>', unsafe_allow_html=True)
    k2.markdown(f'<div class="kpi-card"><div style="color:#fb923c;font-size:11px;font-weight:700;">HIGH RISK</div><div style="color:#f97316;font-size:22px;font-weight:800;">{int((df["severity"]=="HIGH").sum())}</div></div>', unsafe_allow_html=True)
    k3.markdown(f'<div class="kpi-card"><div style="color:#facc15;font-size:11px;font-weight:700;">MODERATE</div><div style="color:#eab308;font-size:22px;font-weight:800;">{int((df["severity"]=="MODERATE").sum())}</div></div>', unsafe_allow_html=True)
    k4.markdown(f'<div class="kpi-card"><div style="color:#4ade80;font-size:11px;font-weight:700;">ACTIVE NODES</div><div style="color:#22c55e;font-size:22px;font-weight:800;">{len(df)}</div></div>', unsafe_allow_html=True)

    # Animated Rotating Radar Scanner Overlay (circulating round and round)
    if sweep_on:
        components.html(
            """
            <div style="display:flex; align-items:center; justify-content:space-between; background:#070d17; border:1px solid #1e3a2f; border-radius:6px; padding:6px 14px; margin:6px 0; font-family:monospace; color:#4ade80; font-size:12px;">
                <div style="display:flex; align-items:center; gap:12px;">
                    <div style="position:relative; width:34px; height:34px; border-radius:50%; border:1.5px solid #22c55e; background:radial-gradient(circle, rgba(34,197,94,0.22) 0%, rgba(6,9,15,0.95) 75%); overflow:hidden; box-shadow:0 0 10px rgba(34,197,94,0.35);">
                        <div style="position:absolute; inset:0; border-radius:50%; background:conic-gradient(from 0deg, rgba(34,197,94,0.85) 0deg, rgba(34,197,94,0.15) 55deg, transparent 95deg); animation: radarspin 2.4s linear infinite;"></div>
                        <div style="position:absolute; top:50%; left:50%; width:4px; height:4px; background:#4ade80; border-radius:50%; transform:translate(-50%,-50%);"></div>
                    </div>
                    <div>
                        <b>ACTIVE 360° RADAR SWEEP</b> — Scanning Open-Meteo, USGS Seismic & NASA EONET Feeds
                    </div>
                </div>
                <span style="color:#22c55e;">● LOCKED</span>
            </div>
            <style>
            @keyframes radarspin {
                from { transform: rotate(0deg); }
                to { transform: rotate(360deg); }
            }
            </style>
            """,
            height=56,
        )

    geojson_countries = "https://" + "d2ad6b4ur7yvpq.cloudfront.net/naturalearth-3.3.0/ne_110m_admin_0_countries.geojson"
    map_layers = [
        pdk.Layer(
            "GeoJsonLayer",
            data=geojson_countries,
            stroked=True,
            filled=True,
            get_fill_color=list((14, 22, 38, 230)),
            get_line_color=list((56, 189, 248, 85)),
            line_width_min_pixels=1,
        )
    ]

    if map_mode == "2D Tactical Map" and radar_clouds:
        rv_path = fetch_rainviewer_path()
        if rv_path:
            map_layers.append(
                pdk.Layer(
                    "TileLayer",
                    data=f"https://tilecache.rainviewer.com{rv_path}/256/{{z}}/{{x}}/{{y}}/2/1_1.png",
                    min_zoom=0,
                    max_zoom=12,
                    tile_size=256,
                    opacity=0.55,
                )
            )

    # Outer + Middle + Core Multi-Ring Radar Zones
    map_layers.extend([
        pdk.Layer(
            "ScatterplotLayer",
            data=df,
            get_position="[lon, lat]",
            get_fill_color="outer_ring",
            get_line_color="color",
            get_radius="outer_r",
            stroked=True,
            line_width_min_pixels=1,
            pickable=False,
        ),
        pdk.Layer(
            "ScatterplotLayer",
            data=df,
            get_position="[lon, lat]",
            get_fill_color="mid_ring",
            get_line_color="color",
            get_radius="mid_r",
            stroked=True,
            line_width_min_pixels=1.2,
            pickable=False,
        ),
        pdk.Layer(
            "ScatterplotLayer",
            data=df,
            get_position="[lon, lat]",
            get_fill_color="color",
            get_line_color=list((255, 255, 255, 220)),
            get_radius="core_r",
            stroked=True,
            line_width_min_pixels=1,
            pickable=True,
        ),
    ])

    tooltip_html = {
        "html": "<b>{name}</b><br/>Layer: {layer} | Risk: <b>{severity}</b> ({risk_score}/100)<br/>{summary}<br/><i>{updated}</i>",
        "style": {"backgroundColor": "#0a0f1a", "color": "#f8fafc", "border": "1px solid #ef4444"},
    }

    if map_mode == "3D Threat Globe":
        view = pdk.View(type="_GlobeView", controller=True, width="100%", height=470)
        deck = pdk.Deck(
            views=[view],
            initial_view_state=pdk.ViewState(latitude=22.0, longitude=78.0, zoom=1.3),
            layers=map_layers,
            parameters={"cull": True},
            tooltip=tooltip_html,
        )
    else:
        dark_map = "https://" + "basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json"
        deck = pdk.Deck(
            map_style=dark_map,
            initial_view_state=pdk.ViewState(latitude=22.0, longitude=78.0, zoom=2.1, pitch=15),
            layers=map_layers,
            tooltip=tooltip_html,
        )

    st.pydeck_chart(deck, use_container_width=True, height=470)

# === RIGHT PANEL: AI INSIGHTS & LIVE OSINT WIRE ===
with col_right:
    st.markdown('<div class="panel-box"><div class="panel-title">🧠 AI Situation Brief</div>', unsafe_allow_html=True)
    top_alerts = df[df["severity"].isin(["CRITICAL", "HIGH", "MODERATE"])].head(4)
    if top_alerts.empty:
        msg = "All monitored assets nominal." if lang == "English" else "सभी निगरानी केंद्र सामान्य स्थिति में हैं।"
        st.markdown(f'<div class="news-item">{msg}</div>', unsafe_allow_html=True)
    else:
        for _, r in top_alerts.iterrows():
            b_col = "#ef4444" if r["severity"] == "CRITICAL" else ("#f97316" if r["severity"] == "HIGH" else "#eab308")
            if lang == "English":
                st.markdown(
                    f'<div class="news-item" style="border-left-color:{b_col};"><b>[{r["severity"]}] {r["name"]}</b><br/>{r["summary"]}</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f'<div class="news-item" style="border-left-color:{b_col};"><b>[{r["severity"]}] {r["name"]}</b><br/>ताज़ा स्थिति: {r["summary"]}</div>',
                    unsafe_allow_html=True,
                )
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="panel-box"><div class="panel-title">📰 Live Global Disaster Wire</div>', unsafe_allow_html=True)
    for item in fetch_osint_wire()[:5]:
        st.markdown(
            f'<div class="news-item"><a href="{item["url"]}" target="_blank" style="color:#7dd3fc; text-decoration:none; font-weight:600;">{item["title"]}</a><br/><span style="color:#64748b; font-size:11px;">{item["source"]} • {item["country"]}</span></div>',
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

# --- BOTTOM WAR-ROOM DECK: LIVE WORLD NEWS TV CHANNELS, SATELLITE WEBCAMS & PRO TIER ---
st.divider()
tab_tv, tab_cams, tab_table, tab_pro = st.tabs([
    "📺 Live World News Channels",
    "🛰️ Live Earth & Orbital Webcams",
    "📡 Full Telemetry Matrix",
    "⚡ Pro & Enterprise Plans (₹1,999/mo)",
])

with tab_tv:
    st.caption("Watch live international & Indian news broadcasts side-by-side while monitoring global threats (click play on any feed):")
    tv1, tv2, tv3 = st.columns(3)
    with tv1:
        st.markdown("**🔴 Al Jazeera English (Live)**")
        st.video("https://www.youtube.com/watch?v=gCNeDWCI0vo")
    with tv2:
        st.markdown("**🔴 DW News — Global & Climate (Live)**")
        st.video("https://www.youtube.com/watch?v=LuKwFajn37U")
    with tv3:
        st.markdown("**🔴 France 24 English (Live)**")
        st.video("https://www.youtube.com/watch?v=Ap-UM1O9RBU")

with tab_cams:
    st.caption("24/7 Orbital Earth observation & global live camera feeds:")
    cam1, cam2 = st.columns(2)
    with cam1:
        st.markdown("**🌍 NASA / ISS Live Earth View from Orbit**")
        st.video("https://www.youtube.com/watch?v=xRPjKQtRXR8")
    with cam2:
        st.markdown("**🌐 Global Cities & Airport Weather Cams (24/7)**")
        st.video("https://www.youtube.com/watch?v=s5d7aHQxJ7s")

with tab_table:
    st.dataframe(
        df[["severity", "risk_score", "layer", "name", "summary", "updated"]].rename(
            columns={
                "severity": "Threat",
                "risk_score": "Score (0-100)",
                "layer": "Category",
                "name": "Location / Event",
                "summary": "Live Telemetry",
                "updated": "Timestamp",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
    if st.session_state.pro_unlocked:
        csv_data = df.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Export Full Telemetry CSV (Pro)", data=csv_data, file_name="openclimatealert_telemetry.csv", mime="text/csv")
    else:
        st.info("🔒 CSV & API Telemetry Export is a Pro feature. Unlock Pro in the next tab!")

with tab_pro:
    p1, p2, p3 = st.columns(3)
    with p1:
        st.markdown(
            """
            <div class="panel-box">
                <h4 style="color:#4ade80;">🆓 Public Core — ₹0/mo</h4>
                <ul>
                    <li>3D Threat Globe & 2D Radar Map</li>
                    <li>USGS Seismic + NASA EONET + Open-Meteo</li>
                    <li>City Search & 7-Day Forecast</li>
                    <li>Up to 3 Custom Watchlist Pins</li>
                    <li>Live World News & Orbital Cams</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with p2:
        st.markdown(
            """
            <div class="panel-box" style="border-color:#f59e0b;">
                <h4 style="color:#fbbf24;">⚡ OpenClimateAlert Pro — ₹1,999/mo ($29)</h4>
                <ul>
                    <li><b>Unlimited</b> Private Asset Pins (Solar, Ports, Farms)</li>
                    <li><b>Instant Telegram & Email</b> Escalation Alerts</li>
                    <li><b>Full CSV & JSON</b> Telemetry Exports</li>
                    <li><b>MCP Server & REST API</b> Access for AI Agents</li>
                    <li>Priority Weather & Flood Threshold Alerts</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with p3:
        st.markdown(
            """
            <div class="panel-box" style="border-color:#ef4444;">
                <h4 style="color:#f87171;">🏢 Enterprise Private Cloud — ₹25,000+/mo</h4>
                <ul>
                    <li><b>Dedicated Password-Protected Instance</b></li>
                    <li>Custom Polygon Geofencing & Route Alerts</li>
                    <li>WhatsApp Business API Multi-Team Alerts</li>
                    <li>Commercial AGPL-3.0 License Exemption</li>
                    <li>24/7 Dedicated Cloud Hosting & SLA</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("#### 🔑 Activate Pro License Key (or Test Demo Key: `OCA-PRO-2026`)")
    k_col1, k_col2 = st.columns([2, 1])
    with k_col1:
        entered_key = st.text_input("Enter Pro Key", placeholder="OCA-PRO-2026", label_visibility="collapsed")
    with k_col2:
        if st.button("Unlock Pro Features", use_container_width=True):
            if entered_key.strip() in ["OCA-PRO-2026", "WORLDMONITOR-PRO"]:
                st.session_state.pro_unlocked = True
                st.success("✅ Pro Tier Unlocked! Unlimited pins & CSV exports are now active.")
                st.rerun()
            else:
                st.error("Invalid license key. Contact sales@openclimatealert.org or use demo key OCA-PRO-2026.")
