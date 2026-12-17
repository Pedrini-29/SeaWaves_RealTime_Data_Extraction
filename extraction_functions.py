#Import useful packages and data
from selenium.webdriver.common.keys import Keys
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from bs4 import BeautifulSoup
import pandas as pd
import datetime

import requests
import json
import os
import re

#defining web scraping function
def scraping_method(url,station,origin):
    if origin in {"REDEXT","REDCOS","ODASMAWS"}:
        return portus_table_scraping(station)
    elif origin=="METOFFICE":
        return met_office_table_scraping(url)
    elif origin == "LABOUEE":
        return labouee_table_scraping(url)

def portus_table_scraping(station):
    table_dict={}
    parameters = ["Hm0","Hmax","MeanDir","MeanDirPeak","Tm02","Tp"]
    yesterday = datetime.date.today() - datetime.timedelta(days=1)
    from_date= yesterday.strftime("%Y%m%d")
    to_date=str(int(from_date)+2)
    for parameter in parameters:
        URL=f"https://poem.puertos.es/portus/StationData?code={station}&params={parameter}&from={from_date}@0000&to={to_date}@0000"
        try:
            raw_data=requests.get(URL, timeout=15)
            if raw_data.text == "Internal Server Error":
                continue
            raw_list=json.loads(raw_data.text)
            if not isinstance(raw_list, list):
                continue
            raw_recent=raw_list[-1][-1]
            date_last, value = raw_recent[0], raw_recent[1][0]
        except (requests.RequestException, json.JSONDecodeError, IndexError, KeyError, TypeError):
            continue
        table_dict[f"{parameter}"]=[value]
        #print(date_last,value)
    #print(table_dict)

    table_df=pd.DataFrame(table_dict)
    try:
        table_df["Fecha  (GMT)"]=datetime.datetime.fromtimestamp(date_last)
    except UnboundLocalError:
        table_df.attrs["warning"] = "No data available from Portus"
    table_df=table_df.rename(columns={'Hm0': 'Altura Signif. del Oleaje (m)', 'Hmax': 'Altura Máxima del Oleaje (m)', 'MeanDir': 'Direcc. Media de Proced. (º)', 'MeanDirPeak': 'Direcc. de pico de proced. (º)', 'Tm02': 'Periodo Medio Tm02 (s)', 'Tp': 'Periodo de Pico (s)'})
    table_df["StationCode"]=station

    return table_df

def met_office_table_scraping(url):
    def _extract_data_value(td):
        if td is None:
            return "N/A"
        el = td.find(attrs={"data-value": True})
        if el is not None and el.get("data-value") not in (None, ""):
            return str(el["data-value"]).strip()
        return "N/A"

    def _extract_wind(td):
        if td is None:
            return "N/A", "N/A"
        speed_el = td.find("span", class_="speed", attrs={"data-value": True})
        dir_el = td.find("span", class_="direction", attrs={"data-value": True})
        if speed_el is not None and dir_el is not None:
            return str(speed_el["data-value"]).strip(), str(dir_el["data-value"]).strip()
        div = td.find("div", attrs={"aria-label": True})
        if div is not None:
            parts = div["aria-label"].split()
            if len(parts) >= 3:
                return parts[0], parts[2]
        return "N/A", "N/A"

    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        response.raise_for_status()
    except requests.RequestException as e:
        empty_df = pd.DataFrame()
        empty_df.attrs["warning"] = f"Failed to fetch Met Office URL: {e}"
        return empty_df

    soup = BeautifulSoup(response.content, "html.parser")
    day_divs = soup.select("div.marine-obs-day")

    if not day_divs:
        empty_df = pd.DataFrame()
        empty_df.attrs["warning"] = f"No marine observation tables found (final URL: {response.url})"
        return empty_df

    records = []

    for day_div in day_divs:
        date_str = (day_div.get("data-content-id") or "").strip()
        table = day_div.find("table")
        if not date_str or table is None:
            continue

        header_row = table.find("tr")
        if header_row is None:
            continue

        time_headers = [
            (th["id"], th.get_text(strip=True))
            for th in header_row.find_all("th")
            if th.get("id")
        ]

        cells_by_time = {time_id: {} for time_id, _ in time_headers}
        for td in table.find_all("td"):
            headers = td.get("headers") or []
            if len(headers) >= 2:
                time_id, metric_id = headers[0], headers[1]
                if time_id in cells_by_time:
                    metric_name = re.sub(r"^d\d+", "", metric_id)
                    cells_by_time[time_id][metric_name] = td

        for time_id, time_str in time_headers:
            metrics = cells_by_time.get(time_id, {})
            temperature = _extract_data_value(metrics.get("Temp"))
            wind_speed, wind_direction = _extract_wind(metrics.get("Wind"))
            humidity = _extract_data_value(metrics.get("Humidity"))
            pressure_raw = _extract_data_value(metrics.get("Pressure"))
            pressure = pressure_raw.split(".")[0] if pressure_raw != "N/A" else "N/A"
            dew_point = _extract_data_value(metrics.get("DewPointTemp"))
            sea_temperature = _extract_data_value(metrics.get("SeaTemp"))
            wave_height = _extract_data_value(metrics.get("WaveHeight"))
            wave_period = _extract_data_value(metrics.get("WavePeriod"))

            records.append({
                "Temperatura (°C)": temperature,
                "Altura Signif. del Oleaje (m)": wave_height,
                "Periodo Medio Tm02 (s)": wave_period,
                "Temperatura del mar (°C)": sea_temperature,
                "Presión atmosférica (hPa)": pressure,
                "Viento (kt)": wind_speed,
                "Dirección del viento": wind_direction,
                "Punto de rocío (°C)": dew_point,
                "Humedad": f"{humidity}%" if humidity != "N/A" else "N/A",
                "Fecha  (GMT)": f"{date_str} {time_str}:00",
            })

    # Place the most recent observation first (index 0)
    records.reverse()
    return pd.DataFrame(records)

    

def labouee_table_scraping(url):
    '''This function take an URL of the real time buoys webpage from the website https://labouee.app/en and extracts the real time data which wwill be plotted in an interactive map
    input -> URL, output -> pandas dataframe with the most recent buoy reading'''
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    driver = webdriver.Chrome(options=chrome_options)
    driver.get(url)
    driver.implicitly_wait(2)
    html = driver.page_source.encode("utf-8")
    driver.quit()

    #Tidy up the HTML code
    soup = BeautifulSoup(html, "html.parser")

    #saves values from the table
    td_texts = [td.get_text(strip=True) for td in soup.find_all("td")]
    #print(td_texts)
    # drop leading empty strings
    while td_texts and td_texts[0] == '':
        del td_texts[0]

    # Check if td_texts is empty after cleaning
    if not td_texts or len(td_texts) < 6:
        empty_df = pd.DataFrame()
        empty_df.attrs["warning"] = f"Expected at least 6 data elements, found {len(td_texts)}"
        return empty_df  # Return empty dataframe instead of crashing

    #we are interested in the fist 8 values
    #extract date and time values for last observation from the raw_extract 
    date_last_raw=td_texts[0].split(" ")
    month_dict = {"jan": 1, "feb":2,"mar":3,"apr":4,"may":5,"jun":6,"jul":7,"aug":8,"sep":9,"oct":10,"nov":11,"dec":12}
    month_last=month_dict[date_last_raw[0].lower()]
    year_last=datetime.date.today().year
    day_last=date_last_raw[1].replace(',','')
    time_last=date_last_raw[2]
    date_last=f"{year_last}-{month_last}-{day_last} {time_last}:00"
    #extract wave values and wave energy
    wave_sig_last=td_texts[1].replace('kJ','').split("m")[0]
    wave_energy=td_texts[1].replace('kJ','').split("m")[1]
    wave_max=td_texts[2].replace('m','')
    wave_period=td_texts[3].replace('s','')
    #extract sea temperature
    sea_temperature=td_texts[5].replace('°C','')

    #convert extracted data to dictionary
    df_dict={"Fecha  (GMT)":date_last,"Altura Signif. del Oleaje (m)":wave_sig_last,"Altura Máxima del Oleaje (m)":wave_max,"Energía del Oleaje (kJ)":wave_energy,"Periodo Medio Tm02 (s)":wave_period,"Temperatura del mar (°C)":sea_temperature}

    #convert disctionary in pd dataframe
    df = pd.DataFrame([df_dict])
    return df

