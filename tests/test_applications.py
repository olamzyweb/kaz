from app.desktop.applications import ApplicationManager

def test_resolve_alias():
    m = ApplicationManager()
    info = m.resolve("chrome")
    assert info is not None
    assert "google-chrome" in info["command"]
    # alias browser
    info2 = m.resolve("browser")
    assert info2 is not None
    assert info2["id"] == "chrome"

def test_is_installed_chrome():
    m = ApplicationManager()
    # chrome is installed on this host
    assert m.is_installed("google-chrome") is True
    assert m.is_installed("nonexistent-app-xyz") is False
