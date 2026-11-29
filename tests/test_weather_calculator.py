"""Tests for Weather and Calculator tools."""
import pytest
from app.tools.weather import WeatherArgs, get_weather_tool
from app.tools.calculator import CalculateArgs, calculate_tool

@pytest.mark.asyncio
async def test_weather_tool():
    ok, result = await get_weather_tool(WeatherArgs(location="London"))
    assert ok
    assert "Weather for" in result
    assert "°C" in result

@pytest.mark.asyncio
async def test_calculator_math():
    ok, result = await calculate_tool(CalculateArgs(expression="25 * 4 + 10"))
    assert ok
    assert "110" in result

@pytest.mark.asyncio
async def test_calculator_temperature_conversion():
    ok, result = await calculate_tool(CalculateArgs(expression="25 c to f"))
    assert ok
    assert "77.00°F" in result
