import streamlit as st
import pandas as pd
import numpy as np
from pyproj import Transformer
from datetime import date
import folium
from streamlit_folium import st_folium

st.title("Bunter den Linden")
st.write("What's flowering around your hives in Berlin")

@st.cache_data
def load_data():
    trees = pd.read_parquet("02_processed_data/bee_trees_clean.parquet")
    windows = pd.read_csv("02_processed_data/flowering_windows_berlin.csv")
    return trees, windows

trees, windows = load_data()

st.write(len(trees), "bee trees loaded")

#setting radius
st.header("Forage around your hives")

radius = st.slider("Radius (metres)", min_value=500, max_value=5000, value=1500, step=250)

if "point" not in st.session_state:
    st.session_state.point = (52.5200, 13.4050)

st.write("Click on the map to choose a spot near your hives (rough location is enough).")

pick_map = folium.Map(location=st.session_state.point, zoom_start=13)
folium.Marker(st.session_state.point, tooltip="Your spot").add_to(pick_map)
folium.Circle(st.session_state.point, radius=radius, fill=True, fill_opacity=0.1).add_to(pick_map)

clicked = st_folium(pick_map, height=400, key="picker")

if clicked and clicked.get("last_clicked"):
    new_point = (clicked["last_clicked"]["lat"], clicked["last_clicked"]["lng"])
    if new_point != st.session_state.point:
        st.session_state.point = new_point
        st.rerun()

lat, lon = st.session_state.point

to_metres = Transformer.from_crs("EPSG:4326", "EPSG:25833", always_xy=True)
px, py = to_metres.transform(lon, lat)

distance = np.sqrt((trees["x"] - px)**2 + (trees["y"] - py)**2)
nearby = trees[distance <= radius]

st.metric("Bee trees within radius", len(nearby))

#mapping
map_points = nearby[["lat", "lon"]].copy()
map_points["size"] = 5
map_points["color"] = "#4d5d53"

hive = pd.DataFrame({"lat": [lat], "lon": [lon], "size": [20], "color": ["#ffd400"]})

st.map(pd.concat([map_points, hive]), latitude="lat", longitude="lon",
       size="size", color="color")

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