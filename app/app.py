import streamlit as st
import pandas as pd
import numpy as np
from pyproj import Transformer
from datetime import date
import folium
from streamlit_folium import st_folium
from folium.plugins import FastMarkerCluster

st.title("Bunter den Linden")
st.write("What's flowering around Berlin beehives")

@st.cache_data
def load_data():
    trees = pd.read_parquet("02_processed_data/bee_trees_clean.parquet")
    windows = pd.read_csv("02_processed_data/flowering_windows_berlin.csv")
    return trees, windows

trees, windows = load_data()

#setting radius
st.header("Forage around your hives")

radius = st.slider("Radius (metres)", min_value=500, max_value=5000, value=1500, step=250)

if "point" not in st.session_state:
    st.session_state.point = (52.5200, 13.4050)

lat, lon = st.session_state.point

#trees within radius 
to_metres = Transformer.from_crs("EPSG:4326", "EPSG:25833", always_xy=True)
px, py = to_metres.transform(lon, lat)

distance = np.sqrt((trees["x"] - px)**2 + (trees["y"] - py)**2)
nearby = trees[distance <= radius]

st.metric("Bee trees within radius", len(nearby))

#map
st.write("Click on the map to choose a spot near your hives (rough location is enough). "
         "Click on empty map space: clicking a cluster just zooms in.")

zoom = 14 if radius <= 1000 else 13 if radius <= 2500 else 12

m = folium.Map(location=[lat, lon], zoom_start=zoom, prefer_canvas=True)
tree_points = {
    "type": "FeatureCollection",
    "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [x, y]}, "properties": {}}
        for x, y in zip(nearby["lon"], nearby["lat"])
    ],
}

folium.GeoJson(
    tree_points,
    marker=folium.CircleMarker(radius=2, weight=0, fill=True,
                               fill_color="#4d5d53", fill_opacity=0.8),
).add_to(m)
folium.Circle([lat, lon], radius=radius, color="#df9f37", fill=True, fill_opacity=0.1).add_to(m)
folium.Marker([lat, lon], tooltip="Your spot", icon=folium.Icon(color="orange")).add_to(m)

clicked = st_folium(m, height=450, key="picker", returned_objects=["last_clicked"])

if clicked and clicked.get("last_clicked"):
    new_point = (clicked["last_clicked"]["lat"], clicked["last_clicked"]["lng"])
    if new_point != st.session_state.point:
        st.session_state.point = new_point
        st.rerun()

#tree names around radius
st.subheader("Bee trees within your radius")
counts = nearby["genus"].value_counts().rename("trees").to_frame()
counts["share"] = (counts["trees"] / counts["trees"].sum() * 100).round(1)
st.dataframe(counts)

#calendar
st.header("Flowering calendar")

chosen = st.date_input("Date", value=date.today())
today_doy = chosen.timetuple().tm_yday 

near_counts = nearby["genus"].value_counts()
windows["trees_nearby"] = windows["genus"].map(near_counts).fillna(0).astype(int)

recent = windows[(windows["median_day"] < today_doy) &
                 (windows["median_day"] >= today_doy - 14)]

st.subheader("Typically started flowering in the past 14 days")
if len(recent) == 0:
    st.write("Nothing typically started flowering in the past 14 days.")
else:
    st.dataframe(recent[["plant", "group", "median_date", "trees_nearby"]], hide_index=True)

soon = windows[(windows["median_day"] >= today_doy) &
               (windows["median_day"] <= today_doy + 14)]

st.subheader("Typically starts flowering in the next 14 days")
if len(soon) == 0:
    st.write("Nothing typically starts flowering in the next 14 days.")
else:
    st.dataframe(soon[["plant", "group", "median_date", "start_date", "end_date", "trees_nearby"]],
                 hide_index=True)

st.subheader("The bee year in Berlin (typical start of flowering, 1991–2020)")
st.dataframe(windows.sort_values("start_day")[["plant", "group", "start_date", "median_date",
                                               "end_date", "n_obs", "trees_nearby"]],
             hide_index=True)