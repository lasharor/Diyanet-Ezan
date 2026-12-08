"""Tests for the ezan playback schedule."""

import importlib.util
import sys
import types
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

_PACKAGE = Path(__file__).parents[1] / "custom_components" / "diyanet_ezan"


def _module(name, **attrs):
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    return module


def _load_ezan():
    """Load ezan.py with stand-ins for Home Assistant, which CI does not install.

    The package __init__ is skipped by registering an empty package, and
    patch.dict removes the stand-ins again so other tests are not affected.
    """
    stubs = {
        "homeassistant": _module("homeassistant"),
        "homeassistant.core": _module("homeassistant.core", HomeAssistant=object, callback=lambda f: f),
        "homeassistant.exceptions": _module("homeassistant.exceptions", HomeAssistantError=Exception),
        "ezan_pkg": _module("ezan_pkg", __path__=[str(_PACKAGE)]),
        "ezan_pkg.const": _module(
            "ezan_pkg.const",
            **{
                name: name
                for name in (
                    "CONF_ANNOUNCE", "CONF_MEDIA", "CONF_MEDIA_PLAYERS", "CONF_ONLY_HOME",
                    "CONF_PRAYERS", "CONF_SABAH_OFFSET", "CONF_SAHUR_MEDIA", "CONF_SAHUR_OFFSET",
                    "CONF_VOLUME", "DEFAULT_PRAYERS", "DEFAULT_SABAH_OFFSET", "LOGGER",
                )
            },
        ),
    }
    with patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location("ezan_pkg.ezan", _PACKAGE / "ezan.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


ezan_schedule = _load_ezan().ezan_schedule


def _at(hour, minute):
    return datetime(2027, 3, 1, hour, minute)


TIMES = {
    "imsak": _at(5, 0), "gunes": _at(6, 30), "ogle": _at(12, 40),
    "ikindi": _at(15, 40), "aksam": _at(18, 20), "yatsi": _at(19, 50),
}


def test_selected_prayers_play_at_their_time():
    plan = ezan_schedule(TIMES, ["ogle", "aksam"], 35, 0, False)
    assert plan == [("ogle", _at(12, 40)), ("aksam", _at(18, 20))]


def test_sabah_plays_before_sunrise():
    assert ezan_schedule(TIMES, ["sabah"], 35, 0, False) == [("sabah", _at(5, 55))]


def test_sahur_only_in_ramadan_with_an_offset():
    assert ezan_schedule(TIMES, [], 35, 45, True) == [("sahur", _at(4, 15))]
    assert ezan_schedule(TIMES, [], 35, 45, False) == []
    assert ezan_schedule(TIMES, [], 35, 0, True) == []


def test_unknown_and_missing_times_are_skipped():
    assert ezan_schedule(TIMES, ["cuma"], 35, 0, False) == []
    assert ezan_schedule({}, ["sabah", "ogle"], 35, 45, True) == []
