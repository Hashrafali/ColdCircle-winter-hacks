from datetime import datetime
import requests

def fetch_cold_wave_advisory(city: str, age_group: str, demo_severe_cold: bool = False):
    temp_c = 15.5
    feels_like_c = 14.2
    wind_kmh = 12.0
    resolved_place = city
    source_note = "Simulated Cold-Wave Demo Data" if demo_severe_cold else "Live Open-Meteo Weather"

    if demo_severe_cold:
        temp_c = 9.2
        feels_like_c = 6.8
        wind_kmh = 22.0
        resolved_place = f"{city} (Simulated Demo)"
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
                        "current": "temperature_2m,apparent_temperature,wind_speed_10m",
                    },
                    timeout=4,
                ).json()
                curr = weather.get("current", {})
                temp_c = float(curr.get("temperature_2m", 16.0))
                feels_like_c = float(curr.get("apparent_temperature", temp_c))
                wind_kmh = float(curr.get("wind_speed_10m", 10.0))
            else:
                source_note = "Weather Unavailable (Using Fallback Estimate)"
        except Exception:
            source_note = "Weather Unavailable (Offline Fallback)"

    updated_at = datetime.now().strftime("%I:%M %p, %d %b")
    is_chilly = feels_like_c <= 14.0 or demo_severe_cold

    if is_chilly:
        severity = "ALERT"
        advisory = (
            f"Cold-Weather Precaution ({resolved_place} | {temp_c}C, Feels like {feels_like_c}C, Wind {wind_kmh} km/h): "
            f"Low temperatures and wind chill require extra care for {age_group}. Dress in warm layered clothing, cover ears and extremities, "
            "keep warm fluids nearby, check local IMD/official weather bulletins before stepping out, and tap 'I'm Okay' below."
        )
    else:
        severity = "NORMAL"
        advisory = (
            f"Winter Wellness Precaution ({resolved_place} | {temp_c}C, Feels like {feels_like_c}C, Wind {wind_kmh} km/h): "
            f"Carry a light warm layer during early morning or evening hours ({age_group}), follow local weather advisories, and confirm check-in on schedule."
        )

    return {
        "place": resolved_place,
        "temp_c": temp_c,
        "feels_like_c": feels_like_c,
        "wind_kmh": wind_kmh,
        "updated_at": updated_at,
        "source_note": source_note,
        "severity": severity,
        "advisory": advisory,
    }
