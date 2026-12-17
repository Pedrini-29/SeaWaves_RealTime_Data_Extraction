import html as html_lib
import math


# Wave-height thresholds shared between map markers and popup headers
def _parse_float(value):
    try:
        num = float(value)
        return None if math.isnan(num) else num
    except (TypeError, ValueError):
        return None


def marker_color(wave):
    """Return Folium icon color based on significant wave height (m)."""
    num = _parse_float(wave)
    if num is None:
        return "gray"
    if num > 6:
        return "black"
    elif num > 4:
        return "red"
    elif num > 2:
        return "orange"
    elif num > 1:
        return "green"
    elif num > 0.5:
        return "blue"
    else:
        return "gray"


def wave_theme(wave):
    """Return (accent_hex, header_gradient, sea_state_label) for wave height (m)."""
    num = _parse_float(wave)
    if num is None:
        return "#64748b", "linear-gradient(135deg, #475569, #64748b)", "Sin dato"
    if num > 6:
        return "#1e293b", "linear-gradient(135deg, #0f172a, #334155)", "Extremo"
    elif num > 4:
        return "#dc2626", "linear-gradient(135deg, #b91c1c, #ef4444)", "Muy alto"
    elif num > 2:
        return "#ea580c", "linear-gradient(135deg, #c2410c, #f97316)", "Alto"
    elif num > 1:
        return "#16a34a", "linear-gradient(135deg, #15803d, #22c55e)", "Moderado"
    elif num > 0.5:
        return "#0284c7", "linear-gradient(135deg, #0369a1, #0ea5e9)", "Suave"
    else:
        return "#64748b", "linear-gradient(135deg, #475569, #64748b)", "Calma"


def _clean_val(val):
    if val is None:
        return None
    if isinstance(val, float) and math.isnan(val):
        return None
    text = str(val).strip()
    if not text or text.lower() in {"nan", "none", "n/a"}:
        return None
    return text


def _fmt_metric(val, unit="", decimals=None):
    text = _clean_val(val)
    if text is None:
        return "—"
    if decimals is not None:
        num = _parse_float(text)
        if num is not None:
            text = f"{num:.{decimals}f}".rstrip("0").rstrip(".")
    return f"{text}{unit}"


def _source_label(conjunto):
    if conjunto in {"REDCOS", "REDEXT", "ODASMAWS"}:
        return f"Portus · {conjunto}"
    if conjunto == "METOFFICE":
        return "Met Office"
    if conjunto == "LABOUEE":
        return "Coriolis Cotier"
    return str(conjunto)


POPUP_CSS = """
<style>
.leaflet-popup-content-wrapper {
    background: #ffffff !important;
    padding: 0 !important;
    border-radius: 12px !important;
    box-shadow: 0 10px 28px rgba(15, 23, 42, 0.22), 0 2px 6px rgba(15, 23, 42, 0.1) !important;
    overflow: hidden;
}

.leaflet-popup-content {
    margin: 0 !important;
    width: auto !important;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    color: #0f172a;
}

.leaflet-popup-tip {
    background: #ffffff !important;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.15) !important;
}

.leaflet-container a.leaflet-popup-close-button {
    top: 10px !important;
    right: 10px !important;
    width: 24px !important;
    height: 24px !important;
    line-height: 22px !important;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.2) !important;
    color: #ffffff !important;
    font-size: 16px !important;
    font-weight: 600 !important;
    text-align: center;
    padding: 0 !important;
    transition: background 0.15s ease;
}

.leaflet-container a.leaflet-popup-close-button:hover {
    background: rgba(255, 255, 255, 0.35) !important;
    color: #ffffff !important;
}

.buoy-card {
    width: 290px;
    box-sizing: border-box;
    background: #ffffff;
}

.buoy-header {
    padding: 13px 38px 12px 15px;
    color: #ffffff;
}

.buoy-title {
    font-size: 14.5px;
    font-weight: 700;
    line-height: 1.25;
    margin: 0 0 4px 0;
    letter-spacing: -0.01em;
}

.buoy-meta {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
    font-size: 11px;
    opacity: 0.92;
}

.buoy-source-pill {
    background: rgba(255, 255, 255, 0.22);
    padding: 1px 7px;
    border-radius: 999px;
    font-weight: 600;
    letter-spacing: 0.01em;
}

.buoy-time {
    font-size: 11px;
    opacity: 0.88;
    margin-top: 5px;
}

.buoy-body {
    padding: 12px 14px 10px 14px;
}

.buoy-hero {
    display: flex;
    align-items: center;
    justify-content: space-between;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 10px 12px;
    margin-bottom: 10px;
}

.buoy-hero-label {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #64748b;
    font-weight: 600;
    margin-bottom: 2px;
}

.buoy-hero-value {
    font-size: 24px;
    font-weight: 800;
    line-height: 1.1;
    color: #0f172a;
}

.buoy-hero-unit {
    font-size: 13px;
    font-weight: 600;
    color: #64748b;
    margin-left: 2px;
}

.buoy-state-badge {
    font-size: 11px;
    font-weight: 700;
    padding: 4px 9px;
    border-radius: 999px;
    color: #ffffff;
    white-space: nowrap;
}

.buoy-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 7px;
}

.buoy-stat {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 7px 9px;
}

.buoy-grid .buoy-stat:last-child:nth-child(odd) {
    grid-column: span 2;
}

.buoy-stat-label {
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    color: #64748b;
    font-weight: 600;
    margin-bottom: 2px;
}

.buoy-stat-value {
    font-size: 13.5px;
    font-weight: 700;
    color: #0f172a;
}

.buoy-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 8px 14px 10px 14px;
    border-top: 1px solid #f1f5f9;
    font-size: 11px;
    color: #64748b;
}

.buoy-link {
    color: #0284c7 !important;
    font-weight: 600;
    text-decoration: none !important;
}

.buoy-link:hover {
    text-decoration: underline !important;
}

.leaflet-tooltip.buoy-tooltip {
    background: rgba(15, 23, 42, 0.92);
    border: none;
    border-radius: 8px;
    color: #ffffff;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    font-size: 12px;
    font-weight: 600;
    padding: 5px 10px;
    box-shadow: 0 4px 14px rgba(15, 23, 42, 0.25);
}

.leaflet-tooltip-top.buoy-tooltip::before {
    border-top-color: rgba(15, 23, 42, 0.92);
}
</style>
"""


def buoy_tooltip_html(station_name, sign_wave):
    """Build a compact hover tooltip showing wave status dot, name, and Hs."""
    accent, _, _ = wave_theme(sign_wave)
    name = html_lib.escape(str(station_name).strip())
    wave_str = _fmt_metric(sign_wave, " m", decimals=2)
    return (
        f'<span style="display:inline-flex;align-items:center;gap:6px;">'
        f'<span style="width:8px;height:8px;border-radius:50%;background:{accent};display:inline-block;"></span>'
        f'<span>{name}</span>'
        f'<span style="opacity:0.75;">&middot;</span>'
        f'<span style="color:#7dd3fc;">{wave_str}</span>'
        f'</span>'
    )


def fancy_html(row, conjunto, station_name=None, source_url=None):
    """Build a modern HTML card for direct use in folium.Popup (no IFrame)."""
    altura_signif = row.get("Altura Signif. del Oleaje (m)")
    altura_max = row.get("Altura Máxima del Oleaje (m)")
    dir_media = row.get("Direcc. Media de Proced. (º)")
    dir_pico = row.get("Direcc. de pico de proced. (º)")
    periodo_medio = row.get("Periodo Medio Tm02 (s)")
    periodo_pico = row.get("Periodo de Pico (s)")
    fecha = _clean_val(row.get("Fecha  (GMT)")) or "Sin fecha"
    energia = row.get("Energía del Oleaje (kJ)")
    temp_mar = row.get("Temperatura del mar (°C)")
    viento = _clean_val(row.get("Viento (kt)"))
    dir_viento = _clean_val(row.get("Dirección del viento"))
    presion = row.get("Presión atmosférica (hPa)")

    station_code = html_lib.escape(str(row["StationCode"]))
    title = html_lib.escape(str(station_name).strip()) if station_name else f"Estación {station_code}"
    source_badge = html_lib.escape(_source_label(conjunto))
    fecha_html = html_lib.escape(fecha)

    accent, gradient, state_label = wave_theme(altura_signif)
    hero_val = _fmt_metric(altura_signif, "", decimals=2)

    # Choose metrics tailored to each dataset
    if conjunto == "REDCOS":
        stats = [
            ("Altura máx. (Hmax)", _fmt_metric(altura_max, " m", decimals=2)),
            ("Dir. media", _fmt_metric(dir_media, "°", decimals=0)),
            ("Periodo medio (Tm02)", _fmt_metric(periodo_medio, " s", decimals=1)),
            ("Periodo de pico", _fmt_metric(periodo_pico, " s", decimals=1)),
        ]
    elif conjunto == "REDEXT":
        stats = [
            ("Altura máx. (Hmax)", _fmt_metric(altura_max, " m", decimals=2)),
            ("Dir. media", _fmt_metric(dir_media, "°", decimals=0)),
            ("Dir. pico", _fmt_metric(dir_pico, "°", decimals=0)),
            ("Periodo medio (Tm02)", _fmt_metric(periodo_medio, " s", decimals=1)),
            ("Periodo de pico", _fmt_metric(periodo_pico, " s", decimals=1)),
        ]
    elif conjunto == "METOFFICE":
        wind_text = f"{viento} kt {dir_viento or ''}".strip() if viento else "—"
        stats = [
            ("Periodo medio (Tm02)", _fmt_metric(periodo_medio, " s", decimals=1)),
            ("Temp. del mar", _fmt_metric(temp_mar, " °C", decimals=1)),
            ("Viento", wind_text),
            ("Presión", _fmt_metric(presion, " hPa", decimals=0)),
        ]
    elif conjunto == "LABOUEE":
        stats = [
            ("Altura máx. (Hmax)", _fmt_metric(altura_max, " m", decimals=2)),
            ("Periodo medio (Tm02)", _fmt_metric(periodo_medio, " s", decimals=1)),
            ("Energía oleaje", _fmt_metric(energia, " kJ", decimals=1)),
            ("Temp. del mar", _fmt_metric(temp_mar, " °C", decimals=1)),
        ]
    else:  # ODASMAWS or other minimal sources
        stats = []

    grid_html = ""
    if stats:
        tiles = "".join(
            f'<div class="buoy-stat">'
            f'<div class="buoy-stat-label">{html_lib.escape(label)}</div>'
            f'<div class="buoy-stat-value">{html_lib.escape(val)}</div>'
            f'</div>'
            for label, val in stats
        )
        grid_html = f'<div class="buoy-grid">{tiles}</div>'

    lat_str = _fmt_metric(row.get("Latitude"), "°", decimals=3)
    lon_str = _fmt_metric(row.get("Longitude"), "°", decimals=3)
    link_html = (
        f'<a class="buoy-link" href="{html_lib.escape(str(source_url))}" target="_blank" rel="noopener">Fuente &#8599;</a>'
        if source_url
        else ""
    )

    unit_html = '<span class="buoy-hero-unit">m</span>' if hero_val != "—" else ""

    return f"""
<div class="buoy-card">
  <div class="buoy-header" style="background: {gradient};">
    <div class="buoy-title">{title}</div>
    <div class="buoy-meta">
      <span class="buoy-source-pill">{source_badge}</span>
      <span>ID {station_code}</span>
    </div>
    <div class="buoy-time">{fecha_html} GMT</div>
  </div>
  <div class="buoy-body">
    <div class="buoy-hero">
      <div>
        <div class="buoy-hero-label">Altura significativa (H&#8320;)</div>
        <div class="buoy-hero-value">{html_lib.escape(hero_val)}{unit_html}</div>
      </div>
      <span class="buoy-state-badge" style="background: {accent};">{state_label}</span>
    </div>
    {grid_html}
  </div>
  <div class="buoy-footer">
    <span>{lat_str}, {lon_str}</span>
    {link_html}
  </div>
</div>
""".strip()


def copernicus_card_html(row):
    """Build a modern HTML card for Copernicus Marine buoy data, showing all available metrics."""
    altura_signif = row.get("Altura Signif. del Oleaje (m)")
    fecha = _clean_val(row.get("Fecha  (GMT)")) or "Sin fecha"
    station_code = html_lib.escape(str(row["StationCode"]))
    title = html_lib.escape(str(row.get("Station_Name") or f"Estación {station_code}").strip())
    network = html_lib.escape(str(row.get("Network") or "Copernicus In Situ").strip())
    source_url = _clean_val(row.get("SourceURL"))

    accent, gradient, state_label = wave_theme(altura_signif)
    hero_val = _fmt_metric(altura_signif, "", decimals=2)

    candidate_stats = [
        ("Altura máx. (Hmax)", _fmt_metric(row.get("Altura Máxima del Oleaje (m)"), " m", decimals=2)),
        ("Periodo medio", _fmt_metric(row.get("Periodo Medio Tm02 (s)"), " s", decimals=1)),
        ("Periodo de pico", _fmt_metric(row.get("Periodo de Pico (s)"), " s", decimals=1)),
        ("Dir. media", _fmt_metric(row.get("Direcc. Media de Proced. (º)"), "°", decimals=0)),
        ("Dir. pico", _fmt_metric(row.get("Direcc. de pico de proced. (º)"), "°", decimals=0)),
        ("Temp. del mar", _fmt_metric(row.get("Temperatura del mar (°C)"), " °C", decimals=1)),
        ("Presión", _fmt_metric(row.get("Presión atmosférica (hPa)"), " hPa", decimals=0)),
    ]

    viento = _clean_val(row.get("Viento (kt)"))
    dir_viento = _clean_val(row.get("Dirección del viento"))
    if viento is not None:
        viento_fmt = _fmt_metric(viento, " kt", decimals=1)
        wind_val = f"{viento_fmt} {dir_viento}".strip() if dir_viento else viento_fmt
        candidate_stats.append(("Viento", wind_val))

    stats = [(label, val) for label, val in candidate_stats if val != "—"]

    grid_html = ""
    if stats:
        tiles = "".join(
            f'<div class="buoy-stat">'
            f'<div class="buoy-stat-label">{html_lib.escape(label)}</div>'
            f'<div class="buoy-stat-value">{html_lib.escape(val)}</div>'
            f'</div>'
            for label, val in stats
        )
        grid_html = f'<div class="buoy-grid">{tiles}</div>'

    lat_str = _fmt_metric(row.get("Latitude"), "°", decimals=3)
    lon_str = _fmt_metric(row.get("Longitude"), "°", decimals=3)
    link_html = (
        f'<a class="buoy-link" href="{html_lib.escape(source_url)}" target="_blank" rel="noopener">Fuente &#8599;</a>'
        if source_url
        else ""
    )
    unit_html = '<span class="buoy-hero-unit">m</span>' if hero_val != "—" else ""

    return f"""
<div class="buoy-card">
  <div class="buoy-header" style="background: {gradient};">
    <div class="buoy-title">{title}</div>
    <div class="buoy-meta">
      <span class="buoy-source-pill">{network}</span>
      <span>ID {station_code}</span>
    </div>
    <div class="buoy-time">{html_lib.escape(fecha)} GMT · Copernicus In Situ</div>
  </div>
  <div class="buoy-body">
    <div class="buoy-hero">
      <div>
        <div class="buoy-hero-label">Altura significativa (H&#8320;)</div>
        <div class="buoy-hero-value">{html_lib.escape(hero_val)}{unit_html}</div>
      </div>
      <span class="buoy-state-badge" style="background: {accent};">{state_label}</span>
    </div>
    {grid_html}
  </div>
  <div class="buoy-footer">
    <span>{lat_str}, {lon_str}</span>
    {link_html}
  </div>
</div>
""".strip()


def c_width(conjunto):
    """Kept for backwards compatibility."""
    return 300


def c_height(conjunto):
    """Kept for backwards compatibility."""
    return 240
