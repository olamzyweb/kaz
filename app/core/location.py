"""Location provider for KAZ AI — IP-based location resolution and geolocation caching."""
from __future__ import annotations
import httpx
from typing import Dict, Any, Optional

_cached_location: Optional[Dict[str, Any]] = None

async def get_current_location(force_refresh: bool = False) -> Dict[str, Any]:
    """Resolves user's current city, region, country, and coordinates via IP geolocation."""
    global _cached_location
    from app.core.config import get_config
    cfg = get_config()
    if cfg.get("location.city"):  # explicit setting beats IP geolocation (which can be wrong on VPNs/mobile networks)
        return {"city": cfg.get("location.city"), "region": cfg.get("location.region", cfg.get("location.city")),
                "country": cfg.get("location.country", ""), "lat": None, "lon": None, "source": "config"}
    if _cached_location and not force_refresh:
        return _cached_location

    # Primary: ip-api.com
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get("http://ip-api.com/json/")
            if resp.status_code == 200:
                d = resp.json()
                if d.get("status") == "success":
                    loc = {
                        "city": d.get("city", "Unknown"),
                        "region": d.get("regionName", ""),
                        "country": d.get("country", ""),
                        "lat": d.get("lat"),
                        "lon": d.get("lon"),
                        "source": "ip-api",
                    }
                    _cached_location = loc
                    return loc
    except Exception:
        pass

    # Fallback: ipapi.co
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get("https://ipapi.co/json/")
            if resp.status_code == 200:
                d = resp.json()
                loc = {
                    "city": d.get("city", "Unknown"),
                    "region": d.get("region", ""),
                    "country": d.get("country_name", ""),
                    "lat": d.get("latitude"),
                    "lon": d.get("longitude"),
                    "source": "ipapi.co",
                }
                _cached_location = loc
                return loc
    except Exception:
        pass

    # Default fallback
    loc = {
        "city": "Unknown",
        "region": "",
        "country": "",
        "lat": None,
        "lon": None,
        "source": "default",
    }
    _cached_location = loc
    return loc
