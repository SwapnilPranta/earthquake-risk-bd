import streamlit as st
import pandas as pd
import requests
import numpy as np
import io
from datetime import date
import folium
from streamlit_folium import st_folium

st.set_page_config(page_title="EQ Risk BD-IN-MM", layout="wide", page_icon="🌍")

st.title("🌍 Earthquake Risk Predictor")
st.subheader("India · Bangladesh · Myanmar | 40-Year Patterns | Next 5 Days Forecast")

with st.sidebar:
    st.header("⚠️ Important")
    st.info("**Educational / Research tool only** — Not official alert. Short-term earthquake prediction is not 100% reliable. Always follow official sources: NCS India, BMD Bangladesh, DMH Myanmar.")
    st.caption("Data: USGS | Model: Poisson background rate | Updated hourly")
    if st.button("🔄 Refresh Data"):
        st.cache_data.clear()

@st.cache_data(ttl=3600)
def load_data():
    url = "https://earthquake.usgs.gov/fdsnws/event/1/query"
    params = {
        "format": "csv",
        "starttime": "1985-01-01",
        "minmagnitude": "4.0",
        "minlatitude": "7.0",
        "maxlatitude": "37.0",
        "minlongitude": "68.0",
        "maxlongitude": "102.0"
    }
    r = requests.get(url, params=params)
    df = pd.read_csv(io.StringIO(r.text))
    df['time_dt'] = pd.to_datetime(df['time']).dt.tz_localize(None)
    return df

df = load_data()
df_m5 = df[df['mag'] >= 5.0].copy()

# 0.5° grid
df_m5['lat_bin'] = (df_m5['latitude'] * 2).round() / 2
df_m5['lon_bin'] = (df_m5['longitude'] * 2).round() / 2

total_days = (df_m5['time_dt'].max() - df_m5['time_dt'].min()).days

# Calculate risk
rates = df_m5.groupby(['lat_bin', 'lon_bin']).size() / total_days
risk_list = []
for (lat, lon), daily_rate in rates.items():
    lambda_5d = daily_rate * 5
    prob = 1 - np.exp(-lambda_5d)
    p = prob * 100
    if p >= 0.05:  # show even small risks
        risk_list.append({'lat': lat, 'lon': lon, 'prob_percent': round(p, 2), 'expected': round(lambda_5d, 3)})

risk_df = pd.DataFrame(risk_list).sort_values('prob_percent', ascending=False)

# Tabs
tab1, tab2, tab3, tab4 = st.tabs(["🗺️ Next 5 Days Risk Map", "🔥 Top 10 Risk Zones", "📊 Historical Stats", "ℹ️ About"])

with tab1:
    st.write("**Next 5 days M≥5 probability** (as of today)")

    m = folium.Map(location=[23.5, 92.0], zoom_start=5.5, tiles="CartoDB positron")

    # Historical heat map (makes Myanmar-BD border glow!)
    heat_data = [[row['latitude'], row['longitude']] for _, row in df_m5.iterrows()]
    folium.plugins.HeatMap(heat_data, radius=15, blur=10, max_zoom=12).add_to(m)

    # Risk circles (now visible even for small probabilities)
    for _, row in risk_df.iterrows():
        p = row['prob_percent']
        if p >= 1.0:
            color, r = "red", 32
        elif p >= 0.5:
            color, r = "orange", 26
        elif p >= 0.2:
            color, r = "yellow", 20
        else:
            color, r = "green", 15
        folium.CircleMarker(
            location=[row['lat'], row['lon']],
            radius=r,
            color=color,
            fill=True,
            fill_opacity=0.7,
            popup=f"<b>{p}%</b> chance of M≥5<br>Expected events: {row['expected']}"
        ).add_to(m)

    # Your cities
    folium.Marker([22.34, 91.82], popup="<b>Chattogram</b><br>Your city", icon=folium.Icon(color="blue", icon="home")).add_to(m)
    folium.Marker([23.81, 90.41], popup="Dhaka", icon=folium.Icon(color="blue")).add_to(m)

    st_folium(m, width=1200, height=600)

    st.caption("Red/Yellow = higher risk | Background glow = where earthquakes happened in last 40 years")

with tab2:
    st.write("**Top 10 Highest Risk Grid Cells (next 5 days)**")
    st.dataframe(risk_df.head(10)[['lat', 'lon', 'prob_percent', 'expected']], use_container_width=True)

with tab3:
    st.write("**Quick 40-Year Facts**")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total M≥4 quakes", f"{len(df):,}")
    with col2:
        st.metric("Strongest", f"M {df['mag'].max()}")
    with col3:
        st.metric("Most active year", df['time_dt'].dt.year.value_counts().idxmax())

    st.write("**Most active 1° areas**")
    df['lat_r'] = df['latitude'].round(0)
    df['lon_r'] = df['longitude'].round(0)
    hot = df.groupby(['lat_r', 'lon_r']).size().nlargest(8)
    st.write(hot)

