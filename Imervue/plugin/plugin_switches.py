"""Turn individual plugins off without deleting them.

A slow or crashing plugin could only be removed by deleting its folder, which
also threw away the models dropped into it. The names here are plugin folder
(or single-file) names, as ``plugin_discovery`` finds them; a plugin listed in
``user_setting_dict["disabled_plugins"]`` is skipped at load time and reported
as turned off in Manage Plugins.
"""
from __future__ import annotations

from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict

DISABLED_KEY = "disabled_plugins"


def disabled_plugins() -> set[str]:
    """The plugin names the user turned off (malformed settings read as none)."""
    stored = user_setting_dict.get(DISABLED_KEY)
    if not isinstance(stored, list):
        return set()
    return {name for name in stored if isinstance(name, str)}


def is_plugin_enabled(name: str) -> bool:
    """Whether the plugin called *name* loads (every plugin does unless turned off)."""
    return name not in disabled_plugins()


def set_plugin_enabled(name: str, enabled: bool) -> None:
    """Turn the plugin *name* on or off for the next load; saved with the settings."""
    names = disabled_plugins()
    if enabled:
        names.discard(name)
    else:
        names.add(name)
    user_setting_dict[DISABLED_KEY] = sorted(names)
    schedule_save()
