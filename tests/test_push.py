import asyncio, json
from unittest import mock
from app.remote import push

def _sub(n="a"):
    return {"endpoint": f"https://push.example/{n}", "keys": {"p256dh": "x", "auth": "y"}}

def test_subscribe_send_and_drop_gone(tmp_path, monkeypatch):
    monkeypatch.setattr(push, "DIR", tmp_path)
    monkeypatch.setattr(push, "KEY_FILE", tmp_path / "k.pem")
    monkeypatch.setattr(push, "SUBS_FILE", tmp_path / "s.json")
    push.add_subscription(_sub("a")); push.add_subscription(_sub("b"))
    assert push.has_subscribers()
    import pywebpush
    class Resp: status_code = 410
    def fake(subscription_info, data, **kw):
        if subscription_info["endpoint"].endswith("/b"):
            raise pywebpush.WebPushException("gone", response=Resp())
        assert json.loads(data)["title"] == "Battery Full"
    with mock.patch("pywebpush.webpush", fake):
        sent = asyncio.run(push.notify("Battery Full", "Boss, unplug", "t"))
    assert sent == 1
    assert [s["endpoint"] for s in push._load()] == ["https://push.example/a"]   # expired one removed

def test_rejects_non_https_subscription(tmp_path, monkeypatch):
    monkeypatch.setattr(push, "SUBS_FILE", tmp_path / "s.json")
    import pytest
    with pytest.raises(ValueError):
        push.add_subscription({"endpoint": "http://x"})
