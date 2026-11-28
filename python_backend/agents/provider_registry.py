"""
Unified Provider & Model Registry for Kruboo AI Assistant.
Provides dynamic registration, credential discovery, model routing, and error mapping
so any OpenAI-compatible or proprietary provider can be onboarded in seconds.
"""

from typing import Dict, Any, Optional, List
import os

class ProviderConfig:
    def __init__(
        self,
        name: str,
        aliases: List[str],
        base_url: Optional[str] = None,
        default_model: str = "gpt-4o-mini",
        env_keys: Optional[List[str]] = None,
        billing_portal: str = "your provider console",
        is_openai_compatible: bool = True,
        supports_vision: bool = True,
        is_cloud: bool = True,
    ):
        self.name = name
        self.aliases = [a.lower() for a in aliases]
        self.base_url = base_url
        self.default_model = default_model
        self.env_keys = env_keys or []
        self.billing_portal = billing_portal
        self.is_openai_compatible = is_openai_compatible
        self.supports_vision = supports_vision
        self.is_cloud = is_cloud

    def matches(self, identifier: str) -> bool:
        if not identifier:
            return False
        ident = identifier.lower().strip()
        return ident == self.name.lower() or ident in self.aliases or any(a in ident for a in self.aliases)


# Built-in Provider Registry
_REGISTERED_PROVIDERS: List[ProviderConfig] = [
    ProviderConfig(
        name="openai",
        aliases=["openai", "gpt", "chatgpt"],
        base_url=None,
        default_model="gpt-4o-mini",
        env_keys=["OPENAI_API_KEY"],
        billing_portal="platform.openai.com",
        is_openai_compatible=True,
        supports_vision=True,
        is_cloud=True
    ),
    ProviderConfig(
        name="anthropic",
        aliases=["anthropic", "claude"],
        base_url="https://api.anthropic.com/v1",
        default_model="claude-sonnet-5-5",
        env_keys=["ANTHROPIC_API_KEY"],
        billing_portal="console.anthropic.com",
        is_openai_compatible=False,
        supports_vision=True,
        is_cloud=True
    ),
    ProviderConfig(
        name="gemini",
        aliases=["gemini", "google", "googlegenerativeai"],
        base_url="https://generativelanguage.googleapis.com",
        default_model="gemini-2.5-flash",
        env_keys=["GEMINI_API_KEY", "GOOGLE_API_KEY"],
        billing_portal="aistudio.google.com",
        is_openai_compatible=False,
        supports_vision=True,
        is_cloud=True
    ),
    ProviderConfig(
        name="deepseek",
        aliases=["deepseek"],
        base_url="https://api.deepseek.com",
        default_model="deepseek-chat",
        env_keys=["DEEPSEEK_API_KEY", "OPENAI_API_KEY"],
        billing_portal="platform.deepseek.com",
        is_openai_compatible=True,
        supports_vision=False,
        is_cloud=True
    ),
    ProviderConfig(
        name="moonshot",
        aliases=["moonshot", "kimi"],
        base_url="https://api.moonshot.cn/v1",
        default_model="moonshot-v1-8k",
        env_keys=["MOONSHOT_API_KEY", "KIMI_API_KEY", "OPENAI_API_KEY"],
        billing_portal="platform.moonshot.cn",
        is_openai_compatible=True,
        supports_vision=True,
        is_cloud=True
    ),
    ProviderConfig(
        name="xai",
        aliases=["xai", "grok"],
        base_url="https://api.x.ai/v1",
        default_model="grok-beta",
        env_keys=["XAI_API_KEY", "GROK_API_KEY", "OPENAI_API_KEY"],
        billing_portal="console.x.ai",
        is_openai_compatible=True,
        supports_vision=False,
        is_cloud=True
    ),
    ProviderConfig(
        name="groq",
        aliases=["groq"],
        base_url="https://api.groq.com/openai/v1",
        default_model="llama-3.3-70b-versatile",
        env_keys=["GROQ_API_KEY", "OPENAI_API_KEY"],
        billing_portal="console.groq.com",
        is_openai_compatible=True,
        supports_vision=False,
        is_cloud=True
    ),
    ProviderConfig(
        name="openrouter",
        aliases=["openrouter"],
        base_url="https://openrouter.ai/api/v1",
        default_model="auto",
        env_keys=["OPENROUTER_API_KEY", "OPENAI_API_KEY"],
        billing_portal="openrouter.ai",
        is_openai_compatible=True,
        supports_vision=True,
        is_cloud=True
    ),
    ProviderConfig(
        name="together",
        aliases=["together", "togetherai"],
        base_url="https://api.together.xyz/v1",
        default_model="meta-llama/Llama-3-70b-chat-hf",
        env_keys=["TOGETHER_API_KEY", "OPENAI_API_KEY"],
        billing_portal="api.together.ai",
        is_openai_compatible=True,
        supports_vision=False,
        is_cloud=True
    ),
    ProviderConfig(
        name="mistral",
        aliases=["mistral", "mistralai"],
        base_url="https://api.mistral.ai/v1",
        default_model="mistral-large-latest",
        env_keys=["MISTRAL_API_KEY", "OPENAI_API_KEY"],
        billing_portal="console.mistral.ai",
        is_openai_compatible=True,
        supports_vision=False,
        is_cloud=True
    ),
    ProviderConfig(
        name="perplexity",
        aliases=["perplexity", "sonar"],
        base_url="https://api.perplexity.ai",
        default_model="sonar-pro",
        env_keys=["PERPLEXITY_API_KEY", "OPENAI_API_KEY"],
        billing_portal="perplexity.ai",
        is_openai_compatible=True,
        supports_vision=False,
        is_cloud=True
    ),
    ProviderConfig(
        name="ollama",
        aliases=["ollama"],
        base_url="http://localhost:11434/v1",
        default_model="llama3",
        env_keys=[],
        billing_portal="localhost:11434",
        is_openai_compatible=True,
        supports_vision=True,
        is_cloud=False
    ),
    ProviderConfig(
        name="custom",
        aliases=["custom", "openai_compatible", "generic", "vllm", "lmstudio", "localai"],
        base_url=None,
        default_model="default",
        env_keys=["CUSTOM_API_KEY", "OPENAI_API_KEY"],
        billing_portal="your custom server",
        is_openai_compatible=True,
        supports_vision=True,
        is_cloud=True
    ),
]

def register_provider(config: ProviderConfig) -> None:
    """Dynamically register a new provider at runtime."""
    # Remove existing with same name if any
    global _REGISTERED_PROVIDERS
    _REGISTERED_PROVIDERS = [p for p in _REGISTERED_PROVIDERS if p.name.lower() != config.name.lower()]
    _REGISTERED_PROVIDERS.append(config)

def find_provider(provider_or_model: str) -> Optional[ProviderConfig]:
    """Find the provider configuration matching a provider name or model identifier."""
    if not provider_or_model:
        return None
    target = provider_or_model.lower().strip()
    # 1. Exact match on name
    for p in _REGISTERED_PROVIDERS:
        if p.name.lower() == target:
            return p
    # 2. Exact match in aliases
    for p in _REGISTERED_PROVIDERS:
        if target in p.aliases:
            return p
    # 3. Substring match
    for p in _REGISTERED_PROVIDERS:
        if any(a in target for a in p.aliases):
            return p
    return None

def resolve_api_key(provider_name: str, user_key: Optional[str] = None) -> str:
    """Resolve API key from explicit user setting or environment variables."""
    if user_key and user_key.strip():
        return user_key.strip()
    
    cfg = find_provider(provider_name)
    if cfg:
        for env_var in cfg.env_keys:
            val = os.getenv(env_var)
            if val and val.strip():
                return val.strip()
    return os.getenv("OPENAI_API_KEY") or ""

def resolve_model_name(provider_name: str, requested_model: Optional[str] = None) -> str:
    """Resolve active model name with sensible fallbacks."""
    cfg = find_provider(provider_name)
    if requested_model and requested_model.strip():
        req = requested_model.strip()
        req_lower = req.lower()
        # If user passed a generic string like 'default' or a legacy/alias model ID
        generic_or_legacy = {"default", "custom", "claude-3", "claude", "claude-3-5-sonnet-20240620", "claude-3-5-sonnet-20241022"}
        if req_lower not in generic_or_legacy:
            return req
    if cfg:
        return cfg.default_model
    return requested_model or "gpt-4o-mini"

def get_billing_portal(provider_name: str) -> str:
    """Get the billing/console URL for a provider error message."""
    cfg = find_provider(provider_name)
    if cfg:
        return cfg.billing_portal
    return "your provider console"

def is_cloud_provider(provider_name: str) -> bool:
    """Check if the provider is a cloud service requiring privacy filtering."""
    cfg = find_provider(provider_name)
    if cfg:
        return cfg.is_cloud
    # Unknown non-local providers are assumed cloud for privacy safety
    return provider_name.lower() not in ["local", "ollama", "litert", "gemma-litert", "llama-3", "mistral"]
