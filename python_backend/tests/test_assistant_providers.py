import unittest
from unittest.mock import patch, MagicMock
import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from agents.assistant import (
    _resolve_kimi_model,
    _get_env_api_key,
    format_api_error,
    _CLOUD_PROVIDERS,
    handle_user_query,
    stream_user_query
)

class TestAssistantKimiProvider(unittest.TestCase):
    def test_kimi_in_cloud_providers(self):
        self.assertIn("kimi", _CLOUD_PROVIDERS)
        self.assertIn("moonshot", _CLOUD_PROVIDERS)

    def test_resolve_kimi_model(self):
        self.assertEqual(_resolve_kimi_model(""), "moonshot-v1-8k")
        self.assertEqual(_resolve_kimi_model("moonshot-v1-32k"), "moonshot-v1-32k")
        self.assertEqual(_resolve_kimi_model("kimi-latest"), "kimi-latest")
        self.assertEqual(_resolve_kimi_model("kimi-k1.5"), "kimi-k1.5")
        self.assertEqual(_resolve_kimi_model("gpt-4o"), "moonshot-v1-8k")

    def test_get_env_api_key(self):
        with patch.dict(os.environ, {"MOONSHOT_API_KEY": "sk-moonshot-test", "OPENAI_API_KEY": "sk-openai-test"}):
            self.assertEqual(_get_env_api_key("kimi"), "sk-moonshot-test")
            self.assertEqual(_get_env_api_key("moonshot"), "sk-moonshot-test")
        
        with patch.dict(os.environ, {"KIMI_API_KEY": "sk-kimi-test"}, clear=True):
            self.assertEqual(_get_env_api_key("kimi"), "sk-kimi-test")

    def test_format_api_error_kimi(self):
        err = Exception("402 Payment Required: insufficient balance")
        formatted = format_api_error(err, "kimi", "moonshot-v1-8k")
        self.assertIn("platform.moonshot.cn", formatted)
        self.assertIn("Insufficient Balance (402)", formatted)

        err_503 = Exception("503 Service Unavailable")
        formatted_503 = format_api_error(err_503, "kimi", "moonshot-v1-8k")
        self.assertIn("Kimi (Moonshot)", formatted_503)

    @patch("openai.OpenAI")
    def test_handle_user_query_kimi(self, mock_openai_cls):
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        mock_choice = MagicMock()
        mock_choice.message.content = "Hello from Kimi model!"
        mock_client.chat.completions.create.return_value = MagicMock(choices=[mock_choice])

        resp, action = handle_user_query(
            query="Hello",
            provider="kimi",
            model="moonshot-v1-128k",
            api_key="sk-test-key",
            allow_web_search=False
        )

        mock_openai_cls.assert_called_once_with(api_key="sk-test-key", base_url="https://api.moonshot.cn/v1")
        mock_client.chat.completions.create.assert_called_once()
        call_kwargs = mock_client.chat.completions.create.call_args[1]
        self.assertEqual(call_kwargs["model"], "moonshot-v1-128k")
        self.assertEqual(resp, "Hello from Kimi model!")

    @patch("openai.OpenAI")
    def test_stream_user_query_kimi(self, mock_openai_cls):
        import asyncio
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client
        
        chunk1 = MagicMock()
        chunk1.choices = [MagicMock(delta=MagicMock(content="Hello "))]
        chunk2 = MagicMock()
        chunk2.choices = [MagicMock(delta=MagicMock(content="world!"))]
        mock_client.chat.completions.create.return_value = [chunk1, chunk2]

        async def _run():
            tokens = []
            async for line in stream_user_query(
                query="Hi",
                provider="kimi",
                model="moonshot-v1-32k",
                api_key="sk-test-key",
                allow_web_search=False
            ):
                parsed = json.loads(line)
                if "token" in parsed:
                    tokens.append(parsed["token"])
            return "".join(tokens)

        result = asyncio.run(_run())
        self.assertEqual(result, "Hello world!")
        mock_openai_cls.assert_called_once_with(api_key="sk-test-key", base_url="https://api.moonshot.cn/v1")

if __name__ == "__main__":
    unittest.main()
