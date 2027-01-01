import json
from typing import cast


def read_registry_tabs(existing_registry: list[str] | None) -> list[dict[str, object]]:
    if existing_registry is None:
        return []

    try:
        registry = json.loads("\n".join(existing_registry))
    except (TypeError, ValueError) as error:
        raise ValueError("Firefox taskbar tabs registry is not valid JSON") from error

    if not isinstance(registry, dict) or not isinstance(registry.get("taskbarTabs"), list):
        raise ValueError("Firefox taskbar tabs registry has an unrecognized structure")

    registry_tabs = registry["taskbarTabs"]
    if not all(isinstance(tab, dict) for tab in registry_tabs):
        raise ValueError("Firefox taskbar tabs registry contains an unrecognized tab")

    return cast(list[dict[str, object]], registry_tabs)
