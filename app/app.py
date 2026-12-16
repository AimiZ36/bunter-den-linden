import streamlit as st
import pandas as pd
import numpy as np
from pyproj import Transformer
from datetime import date
import folium
from streamlit_folium import st_folium

st.set_page_config(page_title="Bunter den Linden", page_icon="app/images/bee_icon.png")
st.logo("app/images/bee_logo.png", size="large")

@st.cache_data
def load_data():
    trees = pd.read_parquet("02_processed_data/bee_trees_clean.parquet")
    windows = pd.read_csv("02_processed_data/flowering_windows_berlin.csv")
    weather = pd.read_parquet("02_processed_data/weather_gts_berlin_daily.parquet")
    thresholds = pd.read_csv("02_processed_data/gts_thresholds_berlin.csv")
    names = pd.read_csv("02_processed_data/bee_tree_names.csv")
    return trees, windows, weather, thresholds, names

trees, windows,weather, thresholds, names = load_data()

display_names = {
    "plant": "Plant",
    "trees": "No. of Trees",
    "group": "Type",
    "median_date": "Typical Start",
    "likely_date": "Forecast Start",
    "earliest_date": "Forecast Earliest",
    "latest_date": "Forecast Latest",
    "trees_nearby": "Trees Nearby",
    "start_date": "Early-year Start",
    "end_date": "Late-year Start",
    "n_obs": "No. of Observations",
    "english": "English Name",
    "genus": "Genus",
    "share": "Share (%)",
}
normal_daily = weather[weather["year"].between(1991, 2020)].groupby("day_of_year")["weighted"].mean()

def forecast_start(year, doy, threshold):
    this_year = weather[(weather["year"] == year) & (weather["day_of_year"] <= doy)]
    crossed = this_year[this_year["gts"] >= threshold]
    if len(crossed) > 0:
        return crossed["day_of_year"].iloc[0]
    gts_now = this_year["gts"].iloc[-1]
    projected = gts_now + normal_daily.loc[doy + 1:].cumsum()
    reached = projected >= threshold
    return reached.idxmax() if reached.any() else np.nan

# ---------- app memory (shared by all pages) ----------
if "point" not in st.session_state:
    st.session_state.point = (52.5200, 13.4050)
if "radius" not in st.session_state:
    st.session_state.radius = 1500
if "chosen" not in st.session_state:
    st.session_state.chosen = date(2026, 5, 15)

# keep slider and date values when their page isn't shown
st.session_state.radius = st.session_state.radius
st.session_state.chosen = st.session_state.chosen

# ---------- sidebar ----------
st.sidebar.title("Bunter den Linden")
st.sidebar.write("What's flowering around Berlin beehives")

# ---------- trees within radius (used on several pages) ----------
lat, lon = st.session_state.point
radius = st.session_state.radius

to_meters = Transformer.from_crs("EPSG:4326", "EPSG:25833", always_xy=True)
px, py = to_meters.transform(lon, lat)

distance = np.sqrt((trees["x"] - px)**2 + (trees["y"] - py)**2)
nearby = trees[distance <= radius]

near_counts = nearby["genus"].value_counts()
windows["trees_nearby"] = windows["genus"].map(near_counts).fillna(0).astype(int)

# ---------- page 1: forage map ----------
def forage_map():
    st.header("Forage around Hives")

    st.slider("Radius (meters)", min_value=500, max_value=5000, step=250, key="radius")
    st.metric("Bee trees within radius", len(nearby))

    st.write("Click on the map to choose a spot near the hives (no data is collected).")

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

    clicked = st_folium(m, height=560, use_container_width=True, key="picker", returned_objects=["last_clicked"])

    if clicked and clicked.get("last_clicked"):
        new_point = (clicked["last_clicked"]["lat"], clicked["last_clicked"]["lng"])
        if new_point != st.session_state.point:
            st.session_state.point = new_point
            st.rerun()

    st.subheader("Bee trees within your radius")
    counts = nearby["genus"].value_counts().rename("trees").reset_index()
    counts = counts.merge(names[["genus", "english"]], on="genus", how="left")
    counts["share"] = (counts["trees"] / counts["trees"].sum() * 100).round(1)

    st.dataframe(counts[["english", "genus", "trees", "share"]].rename(columns=display_names),
                 hide_index=True, column_config={"Share (%)": st.column_config.ProgressColumn(
                     format="%.1f %%", min_value=0, max_value=100)})

# ---------- page 2: flowering & forecast ----------
def flowering():
    st.header("Flowering & Forecast")

    chosen = st.date_input("Date", key="chosen",
                           min_value=date(1991, 1, 1), max_value=date(2026, 12, 8))
    st.caption("Dates up to 8 Dec 2026 (end of the weather data). Update to current day coming soon.")
    doy = chosen.timetuple().tm_yday
    year = chosen.year

    fc = thresholds.merge(windows[["plant", "group", "median_day", "median_date", "trees_nearby"]],
                          on="plant")
    fc["likely_day"] = fc["gts_median"].apply(lambda t: forecast_start(year, doy, t))
    fc["earliest_day"] = fc["gts_low"].apply(lambda t: forecast_start(year, doy, t))
    fc["latest_day"] = fc["gts_high"].apply(lambda t: forecast_start(year, doy, t))

    jan1 = pd.Timestamp(year=year, month=1, day=1)
    for col in ["likely", "earliest", "latest"]:
        fc[col + "_date"] = (jan1 + pd.to_timedelta(fc[col + "_day"] - 1, unit="D")).dt.strftime("%d %b")

    show = ["plant", "group", "median_date", "likely_date", "earliest_date", "latest_date", "trees_nearby"]

    soon = fc[((fc["likely_day"] >= doy) & (fc["likely_day"] <= doy + 14)) |
              ((fc["median_day"] >= doy) & (fc["median_day"] <= doy + 14))]
    st.subheader("Coming up in the next 14 days")
    if len(soon) == 0:
        st.write("Nothing expected to start flowering in the next 14 days.")
    else:
        st.dataframe(soon.sort_values("likely_day")[show].rename(columns=display_names),
                 hide_index=True)

    recent = fc[((fc["likely_day"] < doy) & (fc["likely_day"] >= doy - 14)) |
                ((fc["median_day"] < doy) & (fc["median_day"] >= doy - 14))]
    st.subheader("Started in the past 14 days")
    if len(recent) == 0:
        st.write("Nothing started flowering in the past 14 days.")
    else:
        st.dataframe(recent.sort_values("likely_day")[show].rename(columns=display_names),
                 hide_index=True)

    st.caption("Forecast: plant where its GTS threshold and/or typical calendar window is reached. \n\n"
               "Typical start: median start date (based on 1991 - 2020 observation data). \n\n"
                "Forecast earliest/likely/latest: GTS thresholds (.25, .5, .75). \n\n"
              "Real weather is used up to the chosen date. An estimated 'normal' weather is used afterwards. Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0).")
    
# ---------- page 3: the bee year ----------
def bee_year():
    st.header("The Bee Year in Berlin")
    st.write("Typical start of flowering")
    st.dataframe(windows.sort_values("start_day")[["plant", "group", "start_date", "median_date",
                                                   "end_date", "n_obs", "trees_nearby"]].rename(columns=display_names), hide_index=True)

# ---------- page 4: about ----------
def about():
    st.header("About")
    def about():
        st.header("About")
    st.markdown("""

Bunter den Linden is named after a very special bun bun, the famous avenue of Linden trees in Berlin, and Germans' love of puns. It is a free online app that shows which bee trees - up to a radius of 5km (a bee's flight range) - are in any spot in Berlin, when those plants typically start flowering, and when this year's warmth (GTS) estimate the flowering will start. 

### How the forecast works

The forecast uses the grassland temperature sum (Grünlandtemperatursumme, GTS), which is a methodology from agricultural meteorology to measure the total warmth of a given year. Starting on the 1st of January, every day's mean temperature above 0 °C is calculated; farmers and beekeepers typically consider a GTS of 200 as the start of the spring growing season. Each plant species has its own GTS threshold, dependent on climate and location.

The app uses the real weather info up to the date you choose, then 1991-2020 average for every day after that. The forecast date is the first day the GTS reaches the plant's threshold.

### Limits

- This app shows estimated flowering start dates but does not predict when flowering ends or how much nectar a plant gives in a particular year.
- The observed flowering dates come from a small number of volunteer stations, usually between one to seven reports per plant per year.
- The forecast is least reliable for the earliest plants (hazel, alder, coltsfoot) because late-winter and early-spring weather is less predictable than late-spring/summer.
- The map only shows public trees (street trees and park trees) therefore many plants and flowers in private gardens and properties, and forests are not included.
- The 21 tree genera were chosen from the nectar and pollen ratings of the Bavarian State Institute for Viticulture and Horticulture (LWG, 2019), plus hawthorn and hazel for their timing. Other flowers and plants are planned for the future.

### Data Collection

The app doesn't save the spot you click. It's only kept in memory while your browser session is open, and it isn't written to any file or database. The app runs on Streamlit Community Cloud, with its own privacy policy.

### Data sources

- Trees: Geoportal Berlin, [Baumbestand Berlin](https://gdi.berlin.de/geonetwork/srv/api/records/3368004a-d596-336a-8fdf-c4391f3313dd) (street trees and park trees), WFS download service, retrieved 22 November 2026. Licence: Datenlizenz Deutschland Zero 2.0.
- Flowering dates: Deutscher Wetterdienst, Climate Data Center (CDC), [phenological observations, annual reporters](https://opendata.dwd.de/climate_environment/CDC/observations_germany/phenology/annual_reporters/) (wild plants and fruit, historical and recent), retrieved 8 and 9 December 2026.
- Weather: [Weather data by Open-Meteo.com](https://open-meteo.com/), Historical Weather API (ERA5), daily mean temperature 1991-2026, licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Zippenfenig, P. (2023). Open-Meteo.com Weather API. Zenodo. https://doi.org/10.5281/zenodo.7970649
- Bee tree ratings: LWG Veitshöchheim (2019), [Bienenbäume](https://serviceportal.dgv-intranet.de/files/pdf2/2019-broschre-bienengehoelze-lwg.pdf), nectar (N) and pollen (P) ratings.

### The GTS method

- Forschungszentrum Jülich: [Grassland temperature sum](https://www.fz-juelich.de/en/s/about-us/meteorology/climate-station/grassland-temperature-sum)
- TU Dresden, KlimaKonform: [Klimaindizes Landwirtschaft, Methodenblatt](https://klimakonform.uw.tu-dresden.de/images/pdf/Klimaindizes-Landwirtschaft_Methodenblatt.pdf) (method of Ernst and Loeper)
- DVGW (2018): [Grünlandtemperatursumme GTS 200](https://www.dvgw.de/medien/dvgw/regional/nrw/pdf/landwirtschaft-wasserwirtschaft/2018_Anhang_3_gruenlandtemperatursumme.pdf)

### Who made this

Made by a hobby beekeeper in Berlin, as her first coding project, with AI assistance. Code on [GitHub](https://github.com/AimiZ36/bunter-den-linden). Please don't reuse logo without permission.
""")

#---- navigation ----
pg = st.navigation([
    st.Page(forage_map, title="Forage Map", icon=":material/map:"),
    st.Page(flowering, title="Flowering & Forecast", icon=":material/local_florist:"),
    st.Page(bee_year, title="The Bee Year", icon=":material/calendar_month:"),
    st.Page(about, title="About", icon=":material/info:"),
])
pg.run()