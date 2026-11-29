import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.ai.ollama import OllamaProvider

@pytest.mark.asyncio
async def test_ollama_mock_generate():
    prov = OllamaProvider(host="http://localhost:11434")
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"response": "hello mock", "done": True}
    mock_resp.raise_for_status = MagicMock()
    with patch.object(prov.client, "post", new=AsyncMock(return_value=mock_resp)):
        res = await prov.generate("hello", model="mock")
        assert res.text == "hello mock"
    await prov.close()

@pytest.mark.asyncio
async def test_ollama_list_models_mock():
    prov = OllamaProvider(host="http://localhost:11434")
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"models": [{"name": "gemma3:4b"}]}
    mock_resp.raise_for_status = MagicMock()
    with patch.object(prov.client, "get", new=AsyncMock(return_value=mock_resp)):
        models = await prov.list_models()
        assert "gemma3:4b" in models
    await prov.close()
