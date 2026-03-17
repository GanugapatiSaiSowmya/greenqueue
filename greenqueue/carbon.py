import urllib.request
import json
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# Carbon intensity thresholds in gCO2eq/kWh
# Based on real-world grid data averages
CLEAN_THRESHOLD = 200      # below this = clean, run now
MODERATE_THRESHOLD = 350   # below this = acceptable
# above 350 = dirty, defer if possible

def _fetch_live(zone: str, api_key: str) -> dict:
    """Fetch real carbon intensity from Electricity Maps API."""
    url = f"https://api.electricitymap.org/v3/carbon-intensity/latest?zone={zone}"
    req = urllib.request.Request(
        url,
        headers={"auth-token": api_key}
    )
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))

def _fetch_forecast(zone: str, api_key: str) -> dict:
    """Fetch 72-hour forecast from Electricity Maps API."""
    url = f"https://api.electricitymap.org/v3/carbon-intensity/forecast?zone={zone}"
    req = urllib.request.Request(
        url,
        headers={"auth-token": api_key}
    )
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))

def _simulate_carbon(zone: str) -> dict:
    """
    Simulate realistic carbon intensity when API key is not available.
    Uses time-of-day pattern: cleaner midday (solar), dirtier evening.
    Good enough for development and testing.
    """
    hour = datetime.now().hour
    
    # Realistic diurnal pattern for India's grid
    # Solar peaks around 12-14, demand peaks around 19-21
    if 10 <= hour <= 15:
        intensity = 280   # midday — solar helping
    elif 19 <= hour <= 22:
        intensity = 520   # evening peak — coal heavy
    elif 0 <= hour <= 5:
        intensity = 380   # night — moderate
    else:
        intensity = 420   # morning/late evening

    return {
        "zone": zone,
        "carbonIntensity": intensity,
        "datetime": datetime.now().isoformat(),
        "source": "simulated"
    }

def get_carbon_intensity(zone: str = "IN-SO") -> dict:
    """
    Get current carbon intensity for a grid zone.
    Falls back to simulation if no API key is set.
    
    Returns dict with:
      - zone: grid zone code
      - carbonIntensity: gCO2eq/kWh (lower = cleaner)
      - datetime: timestamp
      - source: "live" or "simulated"
      - label: "clean" / "moderate" / "dirty"
    """
    api_key = os.getenv("ELECTRICITY_MAPS_API_KEY")
    
    if api_key:
        try:
            data = _fetch_live(zone, api_key)
            data["source"] = "live"
        except Exception as e:
            print(f"Live API failed ({e}), falling back to simulation")
            data = _simulate_carbon(zone)
    else:
        data = _simulate_carbon(zone)
    
    # Add human-readable label
    intensity = data["carbonIntensity"]
    if intensity < CLEAN_THRESHOLD:
        data["label"] = "clean"
    elif intensity < MODERATE_THRESHOLD:
        data["label"] = "moderate"
    else:
        data["label"] = "dirty"
    
    return data

def is_clean_now(zone: str = "IN-SO", strict: bool = False) -> bool:
    """
    Simple yes/no — is it a good time to run a task right now?
    strict=True means only run if clean, False allows moderate too.
    """
    data = get_carbon_intensity(zone)
    if strict:
        return data["label"] == "clean"
    return data["label"] in ("clean", "moderate")

def get_best_window(zone: str = "IN-SO", hours_ahead: int = 24) -> dict:
    """
    Find the cleanest hour in the next N hours using forecast.
    Falls back to simulated forecast if no API key or forecast fails.
    """
    api_key = os.getenv("ELECTRICITY_MAPS_API_KEY")

    if api_key:
        try:
            forecast = _fetch_forecast(zone, api_key)
            hours = forecast.get("forecast", [])[:hours_ahead]
            if hours:
                best = min(hours, key=lambda x: x["carbonIntensity"])
                # Normalise keys so callers always get hours_from_now
                best["hours_from_now"] = hours.index(best)
                best["source"] = "live"
                return best
        except Exception as e:
            print(f"Forecast API failed ({e}), using simulation")

    # Simulated forecast
    current_hour = datetime.now().hour
    best_hour = None
    best_intensity = float("inf")
    best_hours_from_now = 0

    for h in range(hours_ahead):
        hour = (current_hour + h) % 24
        if 10 <= hour <= 15:
            intensity = 280
        elif 19 <= hour <= 22:
            intensity = 520
        elif 0 <= hour <= 5:
            intensity = 380
        else:
            intensity = 420

        if intensity < best_intensity:
            best_intensity = intensity
            best_hour = hour
            best_hours_from_now = h

    return {
        "hour": best_hour,
        "carbonIntensity": best_intensity,
        "hours_from_now": best_hours_from_now,
        "source": "simulated"
    }