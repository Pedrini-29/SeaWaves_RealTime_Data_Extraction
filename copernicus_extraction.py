"""Copernicus Marine In Situ extraction module (zero web scraping / zero Selenium).

Downloads near-real-time moored buoy NetCDF files in batch from the Copernicus Marine
Iberia-Biscay-Ireland In Situ TAC dataset (`cmems_obs-ins_ibi_phybgcwav_mynrt_na_irr`)
and extracts the most recent QC-valid wave, wind, pressure, and sea-temperature readings.
"""

from __future__ import annotations

import datetime
import logging
import re
import warnings
from pathlib import Path
from typing import Iterable

import copernicusmarine
import netCDF4
import numpy as np
import pandas as pd
from tqdm import tqdm

COPERNICUS_DATASET_ID = "cmems_obs-ins_ibi_phybgcwav_mynrt_na_irr"

# Compass labels for converting meteorological wind direction degrees -> cardinal text
_COMPASS_16 = (
    "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW",
)

# Variable preference lists covering Portus, CANDHIS, Met Office, and Marine Institute schemas
_VAR_CANDIDATES = {
    "Altura Signif. del Oleaje (m)": ("VHM0", "VAVH", "VGHS"),
    "Altura Máxima del Oleaje (m)": ("VZMX", "VEMH"),
    "Periodo Medio Tm02 (s)": ("VTM02", "VAVT", "VGTA", "VTZA"),
    "Periodo de Pico (s)": ("VTPK",),
    "Direcc. Media de Proced. (º)": ("VMDR", "VDIR"),
    "Direcc. de pico de proced. (º)": ("VPED",),
    "Temperatura del mar (°C)": ("TEMP",),
    "Presión atmosférica (hPa)": ("ATMS",),
    "Viento (kt)": ("WSPD",),
    "Dirección del viento": ("WDIR",),
}


def _deg_to_compass(degrees: float) -> str:
    idx = int(((degrees % 360) + 11.25) // 22.5) % 16
    return _COMPASS_16[idx]


def _extract_latest_var(
    ds: netCDF4.Dataset,
    candidates: Iterable[str],
    good_qc_flags: tuple[int, ...] = (1, 2),
) -> tuple[float | None, str | None, str | None]:
    """Return (latest_value, units, timestamp_str) for the first available candidate variable."""
    if "TIME" not in ds.variables:
        return None, None, None
    time_var = ds.variables["TIME"]

    for var_name in candidates:
        if var_name not in ds.variables:
            continue

        var = ds.variables[var_name]
        if "TIME" not in var.dimensions:
            continue

        raw = np.ma.array(var[:], dtype=float).filled(np.nan)
        qc_name = f"{var_name}_QC"
        if qc_name in ds.variables:
            qc = np.ma.array(ds.variables[qc_name][:], dtype=float).filled(np.nan)
            good_mask = np.isin(qc, good_qc_flags)
            # Only apply QC filter when the station actually populates valid QC flags
            if np.any(good_mask):
                raw = np.where(good_mask, raw, np.nan)

        # Collapse DEPTH (or any non-TIME trailing axes) ignoring NaNs
        time_axis = var.dimensions.index("TIME")
        if raw.ndim > 1:
            other_axes = tuple(ax for ax in range(raw.ndim) if ax != time_axis)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", category=RuntimeWarning)
                series = np.nanmean(raw, axis=other_axes)
        else:
            series = raw

        valid_idx = np.flatnonzero(np.isfinite(series))
        if valid_idx.size == 0:
            continue

        last_i = int(valid_idx[-1])
        last_val = float(series[last_i])
        dt_obj = netCDF4.num2date(
            time_var[last_i],
            units=getattr(time_var, "units", "days since 1950-01-01T00:00:00Z"),
            calendar=getattr(time_var, "calendar", "standard"),
        )
        ts_str = dt_obj.strftime("%Y-%m-%d %H:%M:%S")
        units = str(getattr(var, "units", "")).strip()
        return last_val, units, ts_str

    return None, None, None


def parse_buoy_netcdf(nc_path: Path, station_row: pd.Series) -> dict | None:
    """Parse a single Copernicus In Situ mooring NetCDF file into a flat observation dict."""
    with netCDF4.Dataset(nc_path, mode="r") as ds:
        wave_hs, _, wave_ts = _extract_latest_var(ds, _VAR_CANDIDATES["Altura Signif. del Oleaje (m)"])
        if wave_hs is None:
            return None

        record: dict = {
            "StationCode": station_row["StationCode"],
            "Station_Name": str(station_row["Station_Name"]).strip(),
            "Network": str(station_row["Network"]).strip(),
            "Latitude": float(station_row["Latitude"]),
            "Longitude": float(station_row["Longitude"]),
            "SourceURL": str(station_row.get("SourceURL", "")).strip(),
            "CopernicusPrefix": str(station_row["CopernicusPrefix"]).strip(),
            "Altura Signif. del Oleaje (m)": round(wave_hs, 2),
        }

        latest_ts = wave_ts
        for col, candidates in _VAR_CANDIDATES.items():
            if col == "Altura Signif. del Oleaje (m)":
                continue
            val, units, ts = _extract_latest_var(ds, candidates)
            if val is None:
                continue

            if col == "Viento (kt)":
                # Copernicus WSPD is normally m/s; convert to knots unless already in kt
                if "kt" not in units.lower() and "knot" not in units.lower():
                    val = val * 1.943844
                record[col] = round(val, 1)
            elif col == "Dirección del viento":
                record[col] = _deg_to_compass(val)
            elif col == "Presión atmosférica (hPa)":
                # Convert Pa -> hPa if needed
                if val > 2000 or units.lower() == "pa":
                    val = val / 100.0
                record[col] = round(val, 0)
            elif col in {"Direcc. Media de Proced. (º)", "Direcc. de pico de proced. (º)"}:
                record[col] = round(val, 0)
            else:
                record[col] = round(val, 2)

            if latest_ts is None and ts is not None:
                latest_ts = ts

        record["Fecha  (GMT)"] = latest_ts or "N/A"
        return record


def _build_day_regex(day_str: str, prefixes: list[str]) -> str:
    escaped = "|".join(re.escape(p) for p in prefixes)
    return rf".*latest/{day_str}/({escaped})_{day_str}\.nc$"


def fetch_copernicus_buoys(
    stations_df: pd.DataFrame,
    data_dir: str | Path = "copernicus_data",
    lookback_days: int = 2,
    dataset_id: str = COPERNICUS_DATASET_ID,
    quiet_cmems_logs: bool = True,
) -> tuple[pd.DataFrame, list[tuple[object, str, str, str]]]:
    """Batch-download and parse the latest Copernicus Marine data for all stations.

    Parameters
    ----------
    stations_df : pd.DataFrame
        Catalog with columns StationCode, Station_Name, Latitude, Longitude, Network, CopernicusPrefix.
    data_dir : str | Path
        Local directory where NetCDF files are cached/overwritten.
    lookback_days : int
        Number of UTC days to check (0 = today only, 1 = today + yesterday, 2 = last 3 days).
    dataset_id : str
        Copernicus Marine In Situ dataset ID.
    quiet_cmems_logs : bool
        Suppress verbose INFO logs from `copernicusmarine` so progress bars stay clean.

    Returns
    -------
    (recent_df, failed_stations)
        recent_df: DataFrame with one row per active buoy (most recent valid observation).
        failed_stations: list of (StationCode, Station_Name, Network, reason) tuples.
    """
    out_dir = Path(data_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cmems_logger = logging.getLogger("copernicusmarine")
    prev_level = cmems_logger.level
    if quiet_cmems_logs:
        cmems_logger.setLevel(logging.WARNING)

    today_utc = datetime.datetime.now(datetime.timezone.utc).date()
    remaining_prefixes = [str(p).strip() for p in stations_df["CopernicusPrefix"]]
    files_by_prefix: dict[str, Path] = {}

    try:
        day_offsets = list(range(lookback_days + 1))
        with tqdm(total=len(remaining_prefixes), desc="Fetching Copernicus buoys", unit="buoy") as pbar:
            for offset in day_offsets:
                if not remaining_prefixes:
                    break
                day_str = (today_utc - datetime.timedelta(days=offset)).strftime("%Y%m%d")
                pbar.set_postfix_str(f"UTC {day_str}")

                res = copernicusmarine.get(
                    dataset_id=dataset_id,
                    dataset_part="latest",
                    regex=_build_day_regex(day_str, remaining_prefixes),
                    output_directory=out_dir,
                    no_directories=True,
                    overwrite=True,
                    disable_progress_bar=True,
                )

                found_this_day = set()
                for f in res.files:
                    stem = Path(f.filename).stem  # e.g. GL_TS_MO_6200066_20261217
                    prefix = stem.rsplit("_", 1)[0]
                    if prefix in remaining_prefixes and prefix not in files_by_prefix:
                        files_by_prefix[prefix] = Path(f.file_path)
                        found_this_day.add(prefix)

                if found_this_day:
                    pbar.update(len(found_this_day))
                    remaining_prefixes = [p for p in remaining_prefixes if p not in found_this_day]

            # Complete progress bar accounting for offline buoys
            if remaining_prefixes:
                pbar.update(len(remaining_prefixes))
    finally:
        if quiet_cmems_logs:
            cmems_logger.setLevel(prev_level)

    records: list[dict] = []
    failed_stations: list[tuple[object, str, str, str]] = []

    for _, row in stations_df.iterrows():
        prefix = str(row["CopernicusPrefix"]).strip()
        code = row["StationCode"]
        name = str(row["Station_Name"]).strip()
        network = str(row["Network"]).strip()

        nc_path = files_by_prefix.get(prefix)
        if nc_path is None:
            failed_stations.append(
                (code, name, network, f"No Copernicus file in last {lookback_days + 1} day(s) ({prefix})")
            )
            continue

        try:
            rec = parse_buoy_netcdf(nc_path, row)
        except Exception as exc:
            failed_stations.append((code, name, network, f"Failed to parse {nc_path.name}: {exc}"))
            continue

        if rec is None:
            failed_stations.append((code, name, network, f"No valid wave height in {nc_path.name}"))
            continue

        records.append(rec)

    recent_df = pd.DataFrame(records)
    return recent_df, failed_stations
