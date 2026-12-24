"""Unit tests for LLMClient Hugging Face and OpenAI-compatible modes."""

from cost_optimizer.config.settings import settings
from cost_optimizer.llm.client import LLMClient


def test_llm_client_openai_compatible_base_url(mocker, monkeypatch):
    monkeypatch.setattr(settings, "llm_base_url", "http://localhost:11434/v1")
    monkeypatch.setattr(settings, "llm_api_key", "ollama")
    monkeypatch.setattr(settings, "model_id", "qwen2.5:7b")

    mock_response = mocker.MagicMock()
    mock_response.json.return_value = {
        "choices": [{"message": {"content": '{"project_name": "Demo"}'}}]
    }
    mock_response.raise_for_status.return_value = None
    mock_post = mocker.patch("cost_optimizer.llm.client.httpx.post", return_value=mock_response)

    client = LLMClient()
    result = client.generate_json("Extract profile")

    assert result == {"project_name": "Demo"}
    mock_post.assert_called_once()
    call_kwargs = mock_post.call_args.kwargs
    assert call_kwargs["json"]["model"] == "qwen2.5:7b"
