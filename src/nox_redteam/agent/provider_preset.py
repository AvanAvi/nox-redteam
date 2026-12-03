"""Data class and list of the free model providers the harness knows how to reach."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderPreset:
  """Where a chat-completions server lives, which variable holds its key and how fast to call it.

  f_min_interval is the pause in seconds between two requests, chosen to stay under the free
  tier's requests-per-minute limit. s_key_env is "" for a server that needs no key.
  """

  s_name: str
  s_base_url: str
  s_key_env: str
  f_min_interval: float
  s_note: str


# Free tiers as described by provider pages and comparison guides in December 2026. Limits change
# often; --min-interval overrides the pause. No paid provider is listed on purpose (see D10).
T_FREE_PROVIDERS = (
  ProviderPreset(
    s_name="ollama", s_base_url="http://localhost:11434/v1", s_key_env="", f_min_interval=0.0,
    s_note="local open-weight models through Ollama; no key, no rate limit, speed depends on the PC",
  ),
  ProviderPreset(
    s_name="groq", s_base_url="https://api.groq.com/openai/v1", s_key_env="GROQ_API_KEY", f_min_interval=2.5,
    s_note="free plan around 30 requests a minute and a daily token cap",
  ),
  ProviderPreset(
    s_name="openrouter", s_base_url="https://openrouter.ai/api/v1", s_key_env="OPENROUTER_API_KEY", f_min_interval=3.5,
    s_note="only model ids ending in :free are free; around 20 requests a minute and 50 a day",
  ),
  ProviderPreset(
    s_name="cerebras", s_base_url="https://api.cerebras.ai/v1", s_key_env="CEREBRAS_API_KEY", f_min_interval=13.0,
    s_note="free tier around 5 requests a minute with a large daily token allowance",
  ),
  ProviderPreset(
    s_name="gemini", s_base_url="https://generativelanguage.googleapis.com/v1beta/openai", s_key_env="GEMINI_API_KEY",
    f_min_interval=6.0, s_note="AI Studio free tier; free-tier prompts may be used by Google outside the EU",
  ),
)


def find_preset(s_name: str) -> ProviderPreset:
  """Return the preset with this name or raise ValueError listing the known ones."""
  for obj_preset in T_FREE_PROVIDERS:
    if obj_preset.s_name == s_name:
      return obj_preset
  raise ValueError(f"unknown provider {s_name!r}; known: {', '.join(obj.s_name for obj in T_FREE_PROVIDERS)}")
