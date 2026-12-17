import requests


def fetch_cold_wave_advisory(city: str, age_group: str, demo_severe_cold: bool = False):
    temp_c = 15.5
    wind_kmh = 12.0
    resolved_place = city

    if demo_severe_cold:
        temp_c = 9.2
        wind_kmh = 22.0
        resolved_place = f"{city} (Simulated Heavy Cold-Wave Demo)"
    else:
        try:
            geo = requests.get(
                "https://open-meteo.com",
                params={"name": city, "count": 1, "language": "en", "format": "json"},
                timeout=4,
            ).json()
            if geo.get("results"):
                loc = geo["results"][0]
                resolved_place = f"{loc['name']}, {loc.get('admin1', '')}".strip(", ")
                weather = requests.get(
                    "https://open-meteo.com",
                    params={
                        "latitude": loc["latitude"],
                        "longitude": loc["longitude"],
                        "current": "temperature_2m,wind_speed_10m",
                    },
                    timeout=4,
                ).json()
                curr = weather.get("current", {})
                temp_c = float(curr.get("temperature_2m", 16.0))
                wind_kmh = float(curr.get("wind_speed_10m", 10.0))
        except Exception:
            pass

    is_heavy_cold = temp_c <= 14.0 or demo_severe_cold

    if is_heavy_cold and "Children" in age_group:
        severity = "RED"
        advisory = f"HEAVY COLD ALERT (Children Under 12 | {temp_c}C in {resolved_place}): Do NOT send children outside early morning. Use thermal layers and delay outdoor play until after 8:30 AM."
    elif is_heavy_cold and "Seniors" in age_group:
        severity = "RED"
        advisory = f"HEAVY COLD-WAVE ALERT (Seniors 60+ | {temp_c}C in {resolved_place}): Avoid early morning walks (high blood-pressure & hypothermia risk). Stay indoors until sun-up."
    elif temp_c <= 18.0:
        severity = "AMBER"
        advisory = f"MODERATE WINTER CHILL ({temp_c}C in {resolved_place}): Wear warm layers ({age_group}) and complete your scheduled check-in."
    else:
        severity = "GREEN"
        advisory = f"NORMAL CONDITIONS ({temp_c}C in {resolved_place}): Safe outdoor conditions for {age_group}. Keep your check-in active."

    return {"place": resolved_place, "temp_c": temp_c, "wind_kmh": wind_kmh, "severity": severity, "advisory": advisory}
