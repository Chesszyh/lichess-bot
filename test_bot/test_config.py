"""Test functions for config module."""
import logging
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

from lib import config
import os
from lib.lichess_types import CONFIG_DICT_TYPE


def test_config_assert__false() -> None:
    """Test that config_assert raises an exception with the provided error message."""
    with pytest.raises(Exception, match="some error"):
        config.config_assert(False, "some error")


def test_config_assert__true() -> None:
    """Test that config_assert does not raise when assertion is True."""
    config.config_assert(True, "no error")


def test_config_warn__true(caplog: pytest.LogCaptureFixture) -> None:
    """Test that config_warn does not log a warning when assertion is True."""
    with caplog.at_level(logging.WARNING):
        config.config_warn(True, "this should not appear")
        assert len(caplog.records) == 0  # No warning should be logged


def test_config_warn__false(caplog: pytest.LogCaptureFixture) -> None:
    """Test that config_warn logs a warning when assertion is False."""
    with caplog.at_level(logging.WARNING):
        config.config_warn(False, "test warning message")
        assert "test warning message" in caplog.text
        assert len(caplog.records) == 1
        assert caplog.records[0].levelname == "WARNING"


def test_validate_config__empty_opponent_rating_difference() -> None:
    """Test that an empty matchmaking opponent_rating_difference does not crash the config validation."""
    with open("./config.yml.default") as file:
        CONFIG = yaml.safe_load(file)
    CONFIG["engine"]["protocol"] = "homemade"
    CONFIG["matchmaking"]["allow_matchmaking"] = True
    CONFIG["matchmaking"]["opponent_rating_difference"] = None
    config.insert_default_values(CONFIG)
    config.validate_config(CONFIG)


def test_validate_config__invalid_opponent_specific_polyglot_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    """Opponent-specific polyglot overrides should validate their selection values."""
    raw_config = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {
            "dir": ".",
            "name": "engine",
            "protocol": "uci",
            "polyglot": {
                "enabled": True,
                "book": {"standard": ["book.bin"]},
                "selection": "uniform_random",
                "opponent_selection": {
                    "human": {"selection": "not-a-choice"},
                },
            },
        },
        "challenge": {},
        "matchmaking": {},
    }
    config.insert_default_values(raw_config)
    monkeypatch.setattr(config.os.path, "isdir", lambda _: True)
    monkeypatch.setattr(config.os.path, "isfile", lambda _: True)
    monkeypatch.setattr(config.os, "access", lambda *_: True)

    with pytest.raises(Exception, match="not-a-choice"):
        config.validate_config(raw_config)


@pytest.mark.parametrize("max_depth_by_speed", [
    {"rapid": -1},
    {"not-a-speed": 8},
])
def test_validate_config__invalid_opponent_specific_polyglot_speed_depths(
        monkeypatch: pytest.MonkeyPatch, max_depth_by_speed: dict[str, int]) -> None:
    """Speed-specific polyglot depths should reject invalid fast-game tuning."""
    raw_config = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {
            "dir": ".",
            "name": "engine",
            "protocol": "uci",
            "polyglot": {
                "enabled": True,
                "book": {"standard": ["book.bin"]},
                "opponent_selection": {
                    "bot": {"max_depth_by_speed": max_depth_by_speed},
                },
            },
        },
        "challenge": {},
        "matchmaking": {},
    }
    config.insert_default_values(raw_config)
    monkeypatch.setattr(config.os.path, "isdir", lambda _: True)
    monkeypatch.setattr(config.os.path, "isfile", lambda _: True)
    monkeypatch.setattr(config.os, "access", lambda *_: True)

    with pytest.raises(Exception, match="max_depth_by_speed"):
        config.validate_config(raw_config)


@pytest.mark.parametrize("color_selection", [
    {"green": {"max_depth_by_speed": {"blitz": 0}}},
    {"black": "disable"},
    {"black": {"selection": "bad-choice"}},
    {"black": {"max_depth_by_speed": {"not-a-speed": 0}}},
])
def test_validate_config__invalid_color_specific_polyglot_profile(
        monkeypatch: pytest.MonkeyPatch, color_selection: dict[str, object]) -> None:
    """Color-specific bot book overrides should validate their profile shape."""
    raw_config = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {
            "dir": ".",
            "name": "engine",
            "protocol": "uci",
            "polyglot": {
                "enabled": True,
                "book": {"standard": ["book.bin"]},
                "opponent_selection": {
                    "bot": {"color_selection": color_selection},
                },
            },
        },
        "challenge": {},
        "matchmaking": {},
    }
    config.insert_default_values(raw_config)
    monkeypatch.setattr(config.os.path, "isdir", lambda _: True)
    monkeypatch.setattr(config.os.path, "isfile", lambda _: True)
    monkeypatch.setattr(config.os, "access", lambda *_: True)

    with pytest.raises(Exception, match="color_selection"):
        config.validate_config(raw_config)


def test_insert_default_values__resource_monitor_idle_period_defaults_to_sample_period() -> None:
    """Idle resource sampling should preserve legacy sample cadence unless configured."""
    raw_config = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci"},
        "challenge": {},
        "matchmaking": {},
        "resource_monitor": {"sample_period": 17},
    }

    config.insert_default_values(raw_config)

    assert raw_config["resource_monitor"]["idle_sample_period"] == 17


def test_insert_default_values__adds_high_rated_draw_clock_pressure_defaults() -> None:
    """Legacy configs should get the documented high-rated draw clock-pressure defaults."""
    raw_config: dict[str, Any] = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci"},
        "challenge": {},
        "matchmaking": {},
    }

    config.insert_default_values(raw_config)
    draw_or_resign = raw_config["engine"]["draw_or_resign"]

    assert draw_or_resign["high_rated_accept_draw_clock_pressure_enabled"] is False
    assert draw_or_resign["high_rated_accept_draw_clock_pressure_own_clock_ms"] == 30000
    assert draw_or_resign["high_rated_accept_draw_clock_pressure_opponent_clock_ms"] == 15000


def test_default_config__blitz_high_clock_cap_stays_below_runaway_lc0_spend() -> None:
    """The sample Lc0 blitz profile should not allow repeated 45s high-clock searches."""
    default_config = yaml.safe_load(Path("config.yml.default").read_text())
    blitz_time_management = default_config["engine"]["blitz_time_management"]

    assert blitz_time_management["max_clock_ms"] <= 15000
    assert blitz_time_management["high_clock_ms"] <= 15000
    assert blitz_time_management["force_movetime_threshold_ms"] >= 60000


def test_default_config__bot_fast_games_leave_polyglot_book_early() -> None:
    """Bot-vs-bot bullet and blitz should not follow sharp opening books too deeply."""
    default_config = cast(dict[str, Any], yaml.safe_load(Path("config.yml.default").read_text()))
    bot_selection = default_config["engine"]["polyglot"]["opponent_selection"]["bot"]
    black_selection = bot_selection["color_selection"]["black"]

    assert bot_selection["max_depth_by_speed"]["bullet"] <= 4
    assert bot_selection["max_depth_by_speed"]["blitz"] <= 4
    assert black_selection["max_depth_by_speed"]["bullet"] == 0
    assert black_selection["max_depth_by_speed"]["blitz"] == 0


def test_validate_config__invalid_resource_monitor_idle_period(monkeypatch: pytest.MonkeyPatch) -> None:
    """Idle resource sampling period must be positive."""
    raw_config = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci"},
        "challenge": {},
        "matchmaking": {},
        "resource_monitor": {"idle_sample_period": 0},
    }
    config.insert_default_values(raw_config)
    monkeypatch.setattr(config.os.path, "isdir", lambda _: True)
    monkeypatch.setattr(config.os.path, "isfile", lambda _: True)
    monkeypatch.setattr(config.os, "access", lambda *_: True)

    with pytest.raises(Exception, match="idle_sample_period"):
        config.validate_config(raw_config)


def test_insert_default_values__matchmaking_override_weights_defaults_to_empty() -> None:
    """Matchmaking override weights are optional and default to unweighted selection."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci"},
        "challenge": {},
        "matchmaking": {},
    }

    config.insert_default_values(raw_config)

    assert raw_config["matchmaking"]["override_weights"] == {}


def test_insert_default_values__matchmaking_draw_cooldown_defaults_to_zero() -> None:
    """Post-draw opponent cooldown is opt-in for sparse matchmaking pools."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci"},
        "challenge": {},
        "matchmaking": {},
    }

    config.insert_default_values(raw_config)

    assert raw_config["matchmaking"]["draw_cooldown_minutes"] == 0


def test_insert_default_values__matchmaking_override_retry_defaults_to_false() -> None:
    """Trying other matchmaking overrides after an empty pool is opt-in."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci"},
        "challenge": {},
        "matchmaking": {},
    }

    config.insert_default_values(raw_config)

    assert raw_config["matchmaking"]["try_overrides_on_empty_pool"] is False


def test_insert_default_values__matchmaking_legacy_unknown_cooldown_cap_defaults_to_zero() -> None:
    """Legacy unknown cooldown migration should be opt-in."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci"},
        "challenge": {},
        "matchmaking": {},
    }

    config.insert_default_values(raw_config)

    assert raw_config["matchmaking"]["legacy_unknown_cooldown_max_minutes"] == 0


def test_insert_default_values__matchmaking_dynamic_nobot_cooldown_cap_defaults_to_zero() -> None:
    """Dynamic no-bot cooldown shortening should be opt-in."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci"},
        "challenge": {},
        "matchmaking": {},
    }

    config.insert_default_values(raw_config)

    assert raw_config["matchmaking"]["dynamic_nobot_cooldown_max_minutes"] == 0


def test_insert_default_values__draw_clock_guard_defaults() -> None:
    """Draw clock-advantage guard options should be present after default insertion."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci"},
        "challenge": {},
        "matchmaking": {},
    }

    config.insert_default_values(raw_config)

    draw_cfg = raw_config["engine"]["draw_or_resign"]
    assert draw_cfg["offer_draw_min_rating"] == 0
    assert draw_cfg["offer_draw_clock_advantage_enabled"] is False
    assert draw_cfg["offer_draw_clock_advantage_speeds"] == ["bullet", "blitz"]
    assert draw_cfg["offer_draw_clock_advantage_accept_min_score_cp"] == 0


def test_insert_default_values__polyglot_avoid_moves_defaults_to_empty() -> None:
    """Opening-book move filters should be opt-in."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci", "polyglot": {}},
        "challenge": {},
        "matchmaking": {},
    }

    config.insert_default_values(raw_config)

    assert raw_config["engine"]["polyglot"]["avoid_moves"] == []


def test_insert_default_values__polyglot_book_exit_lockout_defaults_to_zero() -> None:
    """Polyglot lockout after exhausted avoid filters should be opt-in."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci", "polyglot": {}},
        "challenge": {},
        "matchmaking": {},
    }

    config.insert_default_values(raw_config)

    assert raw_config["engine"]["polyglot"]["book_exit_lockout_plies"] == 0


def test_insert_default_values__repetition_guard_opponent_claim_defaults_to_false() -> None:
    """One-ply repetition trap filtering should be opt-in."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci", "repetition_guard": {}},
        "challenge": {},
        "matchmaking": {},
    }

    config.insert_default_values(raw_config)

    assert raw_config["engine"]["repetition_guard"]["avoid_opponent_immediate_claim"] is False


def test_validate_config__rejects_unknown_matchmaking_override_weight(monkeypatch: pytest.MonkeyPatch) -> None:
    """Override weights should only reference the default config or configured overrides."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {"dir": ".", "name": "engine", "protocol": "uci"},
        "challenge": {},
        "matchmaking": {
            "override_weights": {"blitz_fallback": 1},
            "overrides": {},
        },
    }
    config.insert_default_values(raw_config)
    monkeypatch.setattr(os.path, "isdir", lambda _: True)
    monkeypatch.setattr(os.path, "isfile", lambda _: True)
    monkeypatch.setattr(os, "access", lambda *_: True)

    with pytest.raises(Exception, match="override_weights"):
        config.validate_config(raw_config)


def test_validate_config__allows_negative_repetition_guard_gap(monkeypatch: pytest.MonkeyPatch) -> None:
    """A negative repetition gap should allow playing on against slightly higher-rated opponents."""
    raw_config: CONFIG_DICT_TYPE = {
        "token": "token",
        "url": "https://lichess.org",
        "engine": {
            "dir": ".",
            "name": "engine",
            "protocol": "uci",
            "repetition_guard": {"enabled": True, "min_rating_gap": -25},
        },
        "challenge": {},
        "matchmaking": {},
    }
    config.insert_default_values(raw_config)
    monkeypatch.setattr(os.path, "isdir", lambda _: True)
    monkeypatch.setattr(os.path, "isfile", lambda _: True)
    monkeypatch.setattr(os, "access", lambda *_: True)

    config.validate_config(raw_config)
