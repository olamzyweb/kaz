import pytest
from types import SimpleNamespace
from app.ai.router import AIRouter, classify_tier, _cooldown_for

class FakeProv:
    def __init__(self, name, reply="ok", error=None, empty=False):
        self.name, self.reply, self.error, self.empty, self.calls = name, reply, error, empty, []
    async def generate(self, prompt, model=None, images=None, **kw):
        self.calls.append(model)
        if self.error: raise RuntimeError(self.error)
        return SimpleNamespace(text="" if self.empty else f"{self.reply} from {self.name}", tool_calls=[])

ROUTING = {
    "simple": ["groq:fast", "gemini:lite", "openrouter:free"],
    "general": ["openrouter:free", "groq:big", "gemini:lite"],
    "vision": ["gemini:lite", "openrouter:vis"],
}

def make(providers, routing=ROUTING):
    r = AIRouter(providers=providers, routing=routing)
    async def local(prompt, model=None, **kw): return SimpleNamespace(text="local answer", tool_calls=[])
    r.ollama.generate = local
    return r

@pytest.mark.parametrize("text,tier", [
    ("play starboy", "simple"), ("open brave", "simple"), ("what's the weather today", "simple"), ("hello", "simple"),
    ("explain how docker networking works", "general"), ("write an email to my landlord", "general"),
    ("summarize this for me please", "general"),
    ("can you tell me about the history of the nigerian naira and how it got to where it is today", "general"),
])
def test_tier_classification(text, tier):
    assert classify_tier(text) == tier

@pytest.mark.asyncio
async def test_simple_goes_to_groq_general_to_openrouter():
    p = {"groq": FakeProv("groq"), "gemini": FakeProv("gemini"), "openrouter": FakeProv("openrouter")}
    r = make(p)
    assert (await r.generate_fast("hi", tier="simple")).text == "ok from groq"
    assert (await r.generate_fast("hi", tier="general")).text == "ok from openrouter"

@pytest.mark.asyncio
async def test_falls_through_on_error_and_on_empty_reply():
    p = {"groq": FakeProv("groq", error="HTTP 500 boom"), "gemini": FakeProv("gemini", empty=True), "openrouter": FakeProv("openrouter")}
    r = make(p)
    assert (await r.generate_fast("hi", tier="simple")).text == "ok from openrouter"

@pytest.mark.asyncio
async def test_quota_error_cools_the_provider_down():
    groq = FakeProv("groq", error="HTTP 429 Rate limit exceeded: free-models-per-day")
    r = make({"groq": groq, "gemini": FakeProv("gemini"), "openrouter": FakeProv("openrouter")})
    await r.generate_fast("hi", tier="simple")
    await r.generate_fast("hi", tier="simple")
    assert len(groq.calls) == 1                       # second request skipped the cooling-down provider
    assert r.status()["groq"] == "cooling down"

@pytest.mark.asyncio
async def test_everything_down_falls_back_to_local():
    p = {"groq": FakeProv("groq", error="HTTP 500"), "gemini": FakeProv("gemini", error="HTTP 500"), "openrouter": FakeProv("openrouter", error="HTTP 500")}
    assert (await make(p).generate_fast("hi", tier="simple")).text == "local answer"

@pytest.mark.asyncio
async def test_no_cloud_providers_uses_local():
    assert (await make({}).generate_fast("hi", tier="general")).text == "local answer"

@pytest.mark.asyncio
async def test_cloud_vision_prefers_gemini_then_next():
    p = {"gemini": FakeProv("gemini", error="HTTP 500"), "openrouter": FakeProv("openrouter", reply="I see a window")}
    assert "I see a window" in await make(p).cloud_vision("what is this", "b64")
    with pytest.raises(RuntimeError):
        await make({}).cloud_vision("x", "b64")

def test_cooldown_lengths():
    assert _cooldown_for("HTTP 429 Rate limit exceeded: free-models-per-day") == 1800
    assert _cooldown_for("HTTP 429 per-min") == 60
    assert _cooldown_for("HTTP 401 invalid api key") == 3600
    assert _cooldown_for("HTTP 500") == 20
