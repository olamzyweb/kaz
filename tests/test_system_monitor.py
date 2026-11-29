"""Tests for system monitor and device notifications."""
import pytest
from app.desktop.system_monitor import get_connected_usb_devices, get_battery_info, get_network_state

def test_get_battery_info():
    cap, stat = get_battery_info()
    assert isinstance(cap, int)
    assert isinstance(stat, str)

def test_get_network_state():
    state = get_network_state()
    assert state in ("online", "offline")

def test_get_connected_usb_devices():
    devices = get_connected_usb_devices()
    assert isinstance(devices, dict)
    for dev_id, name in devices.items():
        assert not name.startswith("Apple, Inc. iPhone 5/5C/5S")
