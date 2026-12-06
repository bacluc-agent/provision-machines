from typing import Any

from openwebui_env import env_lines

OPENWEBUI: dict[str, Any] = {
    "opencode_api_key": "opencode-key",
    "opencode_api_key_2": "opencode-key-2",
    "opencode_api_key_3": "opencode-key-3",
    "opencode_base_url": "https://opencode.example",
    "requesty_api_key": "requesty-key",
    "requesty_base_url": "https://requesty.example",
    "cortecs_api_key": "cortecs-key",
    "cortecs_base_url": "https://cortecs.example",
    "openwebui_caller_key": "caller-key",
    "zen_model_chat": "zen-chat",
    "zen_model_chat_thinking": "zen-thinking",
    "zen_model_web_research": "zen-research",
    "zen_model_fast": "zen-fast",
    "requesty_model_chat": "requesty-chat",
    "cortecs_model_chat": "cortecs-chat",
    "extra_env": {"CUSTOM_FLAG": "1", "OPENAI_API_KEYS": "duplicate"},
}


def test_env_lines_maps_every_setting_and_appends_extra_env() -> None:
    assert env_lines(OPENWEBUI) == [
        "OPENCODE_API_KEY=opencode-key",
        "OPENCODE_API_KEY_2=opencode-key-2",
        "OPENCODE_API_KEY_3=opencode-key-3",
        "OPENCODE_BASE_URL=https://opencode.example",
        "REQUESTY_API_KEY=requesty-key",
        "REQUESTY_BASE_URL=https://requesty.example",
        "CORTECS_API_KEY=cortecs-key",
        "CORTECS_BASE_URL=https://cortecs.example",
        "OPENWEBUI_CALLER_KEY=caller-key",
        "OPENAI_API_KEYS=caller-key",
        "ZEN_MODEL_CHAT=zen-chat",
        "ZEN_MODEL_CHAT_THINKING=zen-thinking",
        "ZEN_MODEL_WEB_RESEARCH=zen-research",
        "ZEN_MODEL_FAST=zen-fast",
        "REQUESTY_MODEL_CHAT=requesty-chat",
        "CORTECS_MODEL_CHAT=cortecs-chat",
        "CUSTOM_FLAG=1",
    ]


def test_env_lines_keeps_caller_key_as_single_openai_api_keys_entry() -> None:
    lines = env_lines(OPENWEBUI)

    assert lines.count("OPENAI_API_KEYS=caller-key") == 1
    assert "OPENAI_API_KEYS=duplicate" not in lines
