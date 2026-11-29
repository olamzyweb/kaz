"""Weather tool for KAZ AI using wttr.in JSON API."""
from __future__ import annotations
import httpx
from pydantic import BaseModel

class WeatherArgs(BaseModel):
    location: str = "auto"

async def get_weather_tool(args: WeatherArgs) -> tuple[bool, str]:
    """Fetch current weather and forecast for location."""
    location = (args.location or "auto").strip()
    from app.core.location import get_current_location
    if location.lower() in ("auto", "here", "my location", "current location", ""):
        loc_info = await get_current_location()
        city = loc_info.get("city") or "Lagos"
        # A bare city name is ambiguous for wttr.in ("Lagos" resolves to a village in Laos): add the country.
        location = f"{city},{loc_info['country']}" if loc_info.get("country") else city

    url = f"https://wttr.in/{location}?format=j1"

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return False, f"Could not fetch weather: HTTP status {resp.status_code}"
            data = resp.json()

        cond = data["current_condition"][0]
        area = data["nearest_area"][0]
        city_name = area["areaName"][0]["value"]
        country = area["country"][0]["value"]

        temp_c = cond["temp_C"]
        temp_f = cond["temp_F"]
        feels_c = cond["FeelsLikeC"]
        desc = cond["weatherDesc"][0]["value"]
        humidity = cond["humidity"]
        wind_kmh = cond["windspeedKmph"]

        result = (
            f"Weather for {city_name}, {country}:\n"
            f"• Condition: {desc}\n"
            f"• Temperature: {temp_c}°C ({temp_f}°F)\n"
            f"• Feels Like: {feels_c}°C\n"
            f"• Humidity: {humidity}%\n"
            f"• Wind Speed: {wind_kmh} km/h"
        )
        return True, result
    except Exception as e:
        return False, f"Weather lookup failed: {e}"
