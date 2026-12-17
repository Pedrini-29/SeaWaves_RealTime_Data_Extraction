"""Generate the interactive real-time sea wave map directly from Copernicus Marine In Situ API.

Prerequisites:
    pip install copernicusmarine netCDF4 numpy pandas folium tqdm
    copernicusmarine login   # run once to save free Copernicus Marine credentials
"""

from __future__ import annotations

import time
import webbrowser
from pathlib import Path

import folium
import pandas as pd

from copernicus_extraction import fetch_copernicus_buoys
from map_design_functions import (
    POPUP_CSS,
    buoy_tooltip_html,
    copernicus_card_html,
    marker_color,
)

CATALOG_CSV = Path("copernicus_dataset.csv")
DATA_DIR = Path("copernicus_data")
OUTPUT_HTML = Path("buoys_copernicus.html")


def build_map(recent_df: pd.DataFrame, output_html: Path = OUTPUT_HTML) -> folium.Map:
    m = folium.Map(location=[43.26, -2.93], zoom_start=4.5, tiles=None)

    # Ocean bathymetry basemap (default) + CartoDB Voyager toggle
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}",
        attr="Esri",
        name="Esri Ocean",
        show=True,
    ).add_to(m)
    folium.TileLayer(
        tiles="CartoDB voyager",
        name="CartoDB Voyager",
        show=False,
    ).add_to(m)

    m.get_root().html.add_child(folium.Element(POPUP_CSS))

    for _, row in recent_df.iterrows():
        sign_wave = row["Altura Signif. del Oleaje (m)"]
        station_name = row["Station_Name"]

        html = copernicus_card_html(row)
        popup = folium.Popup(html, max_width=310)
        tooltip = folium.Tooltip(
            buoy_tooltip_html(station_name, sign_wave),
            sticky=False,
            direction="top",
            offset=(0, -14),
            class_name="buoy-tooltip",
        )

        folium.Marker(
            [row["Latitude"], row["Longitude"]],
            popup=popup,
            tooltip=tooltip,
            icon=folium.Icon(
                color=marker_color(sign_wave),
                icon_color="white",
                icon="water",
                angle=0,
                prefix="fa",
            ),
        ).add_to(m)

    folium.LayerControl(collapsed=True).add_to(m)
    m.save(str(output_html))
    return m


def main(open_browser: bool = True) -> tuple[pd.DataFrame, list]:
    t0 = time.perf_counter()
    stations_df = pd.read_csv(CATALOG_CSV, encoding="utf-8")

    recent_df, failed_stations = fetch_copernicus_buoys(
        stations_df,
        data_dir=DATA_DIR,
        lookback_days=1,
    )

    if not recent_df.empty:
        build_map(recent_df, OUTPUT_HTML)

    elapsed = time.perf_counter() - t0

    print("\n--- Copernicus Extraction Summary ---")
    print(f"Loaded: {len(recent_df)}/{len(stations_df)} buoys in {elapsed:.1f}s")
    if failed_stations:
        print(f"No data ({len(failed_stations)}):")
        for code, name, network, reason in failed_stations:
            print(f"  - {name} ({code}, {network}): {reason}")
    else:
        print("All buoys loaded successfully.")

    if not recent_df.empty:
        print(f"Map saved to {OUTPUT_HTML}")
        if open_browser:
            webbrowser.open(str(OUTPUT_HTML))

    return recent_df, failed_stations


if __name__ == "__main__":
    main()
