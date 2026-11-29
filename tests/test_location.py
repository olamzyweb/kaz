"""Tests for location resolution module."""
import pytest
from app.core.location import get_current_location

@pytest.mark.asyncio
async def test_get_current_location():
    loc = await get_current_location()
    assert isinstance(loc, dict)
    assert "city" in loc
    assert "country" in loc
    assert "lat" in loc
    assert "lon" in loc
