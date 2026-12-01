"""Code related to the config that lichess-bot uses."""
from __future__ import annotations
import yaml
import os
import logging
import math
from typing import Any
from collections.abc import ItemsView, Callable
from lib.lichess_types import CONFIG_DICT_TYPE, FilterType
from lib.timer import minutes, days

logger = logging.getLogger(__name__)


class Configuration:
    """The config or a sub-config that the bot uses."""

    def __init__(self, parameters: CONFIG_DICT_TYPE) -> None:
        """:param parameters: A `dict` containing the config for the bot."""
        self.config = parameters

    def __getattr__(self, name: str) -> Any:
        """
        Enable the use of `config.key1.key2`.

        :param name: The key to get its value.
        :return: The value of the key.
        """
        return self.lookup(name)

    def lookup(self, name: str) -> Any:
        """
        Get the value of a key.

        :param name: The key to get its value.
        :return: `Configuration` if the value is a `dict` else returns the value.
        """
        data = self.config.get(name)
        return Configuration(data) if isinstance(data, dict) else data

    def items(self) -> ItemsView[str, Any]:
        """:return: All the key-value pairs in this config."""
        return self.config.items()

    def keys(self) -> list[str]:
        """:return: All of the keys in this config."""
        return list(self.config.keys())

    def __or__(self, other: Configuration | CONFIG_DICT_TYPE) -> Configuration:
        """Create a copy of this configuration that is updated with values from the parameter."""
        other_dict = other.config if isinstance(other, Configuration) else other
        return Configuration(self.config | other_dict)

    def __bool__(self) -> bool:
        """Whether `self.config` is empty."""
        return bool(self.config)

    def __getstate__(self) -> CONFIG_DICT_TYPE:
        """Get `self.config`."""
        return self.config

    def __setstate__(self, d: CONFIG_DICT_TYPE) -> None:
        """Set `self.config`."""
        self.config = d


def config_assert(assertion: bool, error_message: str) -> None:
    """Raise an exception if an assertion is false."""
    if not assertion:
        raise Exception(error_message)


def config_warn(assertion: bool, warning_message: str) -> None:
    """Print a warning message if an assertion is false."""
    if not assertion:
        logger.warning(warning_message)


VALID_SPEEDS = ["ultraBullet", "bullet", "blitz", "rapid", "classical"]


def validate_polyglot_max_depth_by_speed(section: CONFIG_DICT_TYPE, path: str) -> None:
    """Validate optional speed-specific polyglot depth overrides."""
    max_depth_by_speed = section.get("max_depth_by_speed") or {}
    config_assert(isinstance(max_depth_by_speed, dict),
                  f"`{path}:max_depth_by_speed` must be a dictionary.")
    config_assert(all(speed in VALID_SPEEDS for speed in max_depth_by_speed),
                  f"`{path}:max_depth_by_speed` must only contain {VALID_SPEEDS}.")
    config_assert(all(isinstance(max_depth, int) and max_depth >= 0
                  for max_depth in max_depth_by_speed.values()),
                  f"`{path}:max_depth_by_speed` depths must be non-negative integers.")


def validate_polyglot_color_selection(section: CONFIG_DICT_TYPE, path: str,
                                      selection_choices: list[str], fallback_selection: str | None,
                                      fallback_normalization: str | None) -> None:
    """Validate optional color-specific polyglot overrides."""
    color_selection = section.get("color_selection") or {}
    config_assert(isinstance(color_selection, dict),
                  f"`{path}:color_selection` must be a dictionary.")
    for color_key, color_cfg in color_selection.items():
        color_path = f"{path}:color_selection:{color_key}"
        config_assert(color_key in ["white", "black"],
                      f"`{color_key}` is not a valid `{path}:color_selection` key. "
                      "Please choose from ['white', 'black'].")
        config_assert(isinstance(color_cfg, dict),
                      f"`{color_path}` must be a dictionary.")
        selection = color_cfg.get("selection", fallback_selection)
        config_assert(selection in selection_choices,
                      f"`{selection}` is not a valid `{color_path}:selection` value. "
                      f"Please choose from {selection_choices}.")
        normalization = color_cfg.get("normalization", fallback_normalization)
        config_assert(normalization in ["none", "max", "sum"],
                      f"`{normalization}` is not a valid choice for `{color_path}:normalization`. "
                      "Please choose from ['none', 'max', 'sum'].")
        validate_polyglot_max_depth_by_speed(color_cfg, color_path)


def check_config_section(config: CONFIG_DICT_TYPE, data_name: str, data_type: type, subsection: str = "") -> None:
    """
    Check the validity of a config section.

    :param config: The config section.
    :param data_name: The key to check its value.
    :param data_type: The expected data type.
    :param subsection: The subsection of the key.
    """
    config_part = config[subsection] if subsection else config
    sub = f"`{subsection}` sub" if subsection else ""
    data_location = f"`{data_name}` subsection in `{subsection}`" if subsection else f"Section `{data_name}`"
    type_error_message: dict[type, str] = {
        str: f"{data_location} must be a string wrapped in quotes.",
        dict: f"{data_location} must be a dictionary with indented keys followed by colons."}
    config_assert(data_name in config_part, f"Your config.yml does not have required {sub}section `{data_name}`.")
    config_assert(isinstance(config_part[data_name], data_type), type_error_message[data_type])


def set_config_default(config: CONFIG_DICT_TYPE, *sections: str, key: str, default: Any,
                       force_empty_values: bool = False) -> CONFIG_DICT_TYPE:
    """
    Fill a specific config key with the default value if it is missing.

    :param config: The bot's config.
    :param sections: The sections that the key is in.
    :param key: The key to set.
    :param default: The default value.
    :param force_empty_values: Whether an empty value should be replaced with the default value.
    :return: The new config with the default value inserted if needed.
    """
    subconfig = config
    for section in sections:
        subconfig = subconfig.setdefault(section, {})
        if not isinstance(subconfig, dict):
            raise Exception(f"The {section} section in {sections} should hold a set of key-value pairs, not a value.")
    if force_empty_values:
        if subconfig.get(key) in [None, ""]:
            subconfig[key] = default
    else:
        subconfig.setdefault(key, default)
    return subconfig


def change_value_to_list(config: CONFIG_DICT_TYPE, *sections: str, key: str) -> None:
    """
    Change a single value to a list. e.g. 60 becomes [60]. Used to maintain backwards compatibility.

    :param config: The bot's config.
    :param sections: The sections that the key is in.
    :param key: The key to set.
    """
    subconfig = set_config_default(config, *sections, key=key, default=[])

    if subconfig[key] is None:
        subconfig[key] = []

    if not isinstance(subconfig[key], list):
        subconfig[key] = [subconfig[key]]


def insert_default_values(CONFIG: CONFIG_DICT_TYPE) -> None:
    """
    Insert the default values of most keys to the config if they are missing.

    :param CONFIG: The bot's config.
    """
    set_config_default(CONFIG, key="abort_time", default=20)
    set_config_default(CONFIG, key="move_overhead", default=1000)
    set_config_default(CONFIG, key="quit_after_all_games_finish", default=False)
    set_config_default(CONFIG, key="rate_limiting_delay", default=0)
    set_config_default(CONFIG, key="pgn_directory", default=None)
    set_config_default(CONFIG, key="pgn_file_grouping", default="game", force_empty_values=True)
    set_config_default(CONFIG, "resource_monitor", key="enabled", default=False)
    set_config_default(CONFIG, "resource_monitor", key="directory", default="resource_records", force_empty_values=True)
    set_config_default(CONFIG, "resource_monitor", key="sample_period", default=5)
    set_config_default(CONFIG, "resource_monitor", key="idle_sample_period",
                       default=CONFIG["resource_monitor"]["sample_period"])
    set_config_default(CONFIG, "arena", key="enabled", default=False)
    set_config_default(CONFIG, "arena", key="teams", default=[], force_empty_values=True)
    change_value_to_list(CONFIG, "arena", key="teams")
    set_config_default(CONFIG, "arena", key="join_teams", default=False)
    set_config_default(CONFIG, "arena", key="team_join_message", default="", force_empty_values=True)
    set_config_default(CONFIG, "arena", key="team_passwords", default={}, force_empty_values=True)
    set_config_default(CONFIG, "arena", key="arena_passwords", default={}, force_empty_values=True)
    set_config_default(CONFIG, "arena", key="max_tournaments", default=20)
    set_config_default(CONFIG, "arena", key="scan_period", default=300)
    set_config_default(CONFIG, "arena", key="pair_period", default=60)
    set_config_default(CONFIG, "arena", key="error_period", default=600)
    set_config_default(CONFIG, "arena", key="team_check_period", default=3600)
    set_config_default(CONFIG, "arena", key="join_created_before_start", default=600)
    set_config_default(CONFIG, "arena", key="min_base", default=0)
    set_config_default(CONFIG, "arena", key="max_base", default=300)
    set_config_default(CONFIG, "arena", key="min_increment", default=0)
    set_config_default(CONFIG, "arena", key="max_increment", default=3)
    set_config_default(CONFIG, "arena", key="variants", default=["standard"], force_empty_values=True)
    change_value_to_list(CONFIG, "arena", key="variants")
    set_config_default(CONFIG, "arena", key="rated_modes", default=["rated", "casual"], force_empty_values=True)
    change_value_to_list(CONFIG, "arena", key="rated_modes")
    set_config_default(CONFIG, "arena", key="statuses", default=["started"], force_empty_values=True)
    change_value_to_list(CONFIG, "arena", key="statuses")
    set_config_default(CONFIG, "arena", key="require_bots_allowed", default=True)
    set_config_default(CONFIG, key="max_takebacks_accepted", default=0, force_empty_values=True)
    set_config_default(CONFIG, "engine", key="interpreter", default=None)
    set_config_default(CONFIG, "engine", key="interpreter_options", default=[], force_empty_values=True)
    change_value_to_list(CONFIG, "engine", key="interpreter_options")
    set_config_default(CONFIG, "engine", key="working_dir", default=os.getcwd(), force_empty_values=True)
    set_config_default(CONFIG, "engine", key="silence_stderr", default=False)
    set_config_default(CONFIG, "engine", "endgame_engine", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "endgame_engine", key="dir", default=CONFIG["engine"].get("dir"))
    set_config_default(CONFIG, "engine", "endgame_engine", key="name", default=CONFIG["engine"].get("name"))
    set_config_default(CONFIG, "engine", "endgame_engine", key="working_dir", default=os.getcwd(), force_empty_values=True)
    set_config_default(CONFIG, "engine", "endgame_engine", key="interpreter", default=None)
    set_config_default(CONFIG, "engine", "endgame_engine", key="interpreter_options", default=[], force_empty_values=True)
    change_value_to_list(CONFIG, "engine", "endgame_engine", key="interpreter_options")
    set_config_default(CONFIG, "engine", "endgame_engine", key="engine_options", default={}, force_empty_values=True)
    set_config_default(CONFIG, "engine", "endgame_engine", key="uci_options", default={}, force_empty_values=True)
    set_config_default(CONFIG, "engine", "endgame_engine", key="max_pieces", default=7)
    set_config_default(CONFIG, "engine", "endgame_engine", key="queenless_max_pieces", default=0)
    set_config_default(CONFIG, "engine", "endgame_engine", key="silence_stderr", default=False)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="normal_draw_accept_enabled", default=False)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_enabled", default=False)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_for_egtb_zero", default=True)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="resign_enabled", default=False)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="resign_for_egtb_minus_two", default=True)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="resign_moves", default=3)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="resign_score", default=-1000)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_moves", default=5)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_score", default=0)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_pieces", default=10)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_rating_gap_limit", default=0)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_min_rating", default=0)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_clock_advantage_enabled", default=False)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_clock_advantage_speeds",
                       default=["bullet", "blitz"])
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_clock_advantage_opponent_ms", default=15000)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_clock_advantage_min_ms", default=60000)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="offer_draw_clock_advantage_accept_min_score_cp",
                       default=0)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="high_rated_accept_draw_enabled", default=False)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="high_rated_accept_draw_min_rating", default=3000)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="high_rated_accept_draw_moves", default=2)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="high_rated_accept_draw_score", default=25)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="high_rated_accept_draw_pieces", default=32)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="high_rated_accept_draw_clock_pressure_enabled",
                       default=False)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="high_rated_accept_draw_clock_pressure_own_clock_ms",
                       default=30000)
    set_config_default(CONFIG, "engine", "draw_or_resign", key="high_rated_accept_draw_clock_pressure_opponent_clock_ms",
                       default=15000)
    set_config_default(CONFIG, "engine", "online_moves", key="max_out_of_book_moves", default=10)
    set_config_default(CONFIG, "engine", "online_moves", key="max_retries", default=2, force_empty_values=True)
    set_config_default(CONFIG, "engine", "online_moves", key="max_depth", default=math.inf, force_empty_values=True)
    set_config_default(CONFIG, "engine", "online_moves", "online_egtb", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "online_moves", "online_egtb", key="source", default="lichess")
    set_config_default(CONFIG, "engine", "online_moves", "online_egtb", key="min_time", default=20)
    set_config_default(CONFIG, "engine", "online_moves", "online_egtb", key="max_time", default=10800)
    set_config_default(CONFIG, "engine", "online_moves", "online_egtb", key="max_pieces", default=7)
    set_config_default(CONFIG, "engine", "online_moves", "online_egtb", key="move_quality", default="best")
    set_config_default(CONFIG, "engine", "online_moves", "chessdb_book", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "online_moves", "chessdb_book", key="min_time", default=20)
    set_config_default(CONFIG, "engine", "online_moves", "chessdb_book", key="max_time", default=10800)
    set_config_default(CONFIG, "engine", "online_moves", "chessdb_book", key="move_quality", default="good")
    set_config_default(CONFIG, "engine", "online_moves", "chessdb_book", key="min_depth", default=20)
    set_config_default(CONFIG, "engine", "online_moves", "lichess_cloud_analysis", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "online_moves", "lichess_cloud_analysis", key="min_time", default=20)
    set_config_default(CONFIG, "engine", "online_moves", "lichess_cloud_analysis", key="max_time", default=10800)
    set_config_default(CONFIG, "engine", "online_moves", "lichess_cloud_analysis", key="move_quality", default="best")
    set_config_default(CONFIG, "engine", "online_moves", "lichess_cloud_analysis", key="min_depth", default=20)
    set_config_default(CONFIG, "engine", "online_moves", "lichess_cloud_analysis", key="min_knodes", default=0)
    set_config_default(CONFIG, "engine", "online_moves", "lichess_cloud_analysis", key="max_score_difference", default=50)
    set_config_default(CONFIG, "engine", "online_moves", "lichess_opening_explorer", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "online_moves", "lichess_opening_explorer", key="min_time", default=20)
    set_config_default(CONFIG, "engine", "online_moves", "lichess_opening_explorer", key="max_time", default=10800)
    set_config_default(CONFIG, "engine", "online_moves", "lichess_opening_explorer", key="source", default="masters")
    set_config_default(CONFIG, "engine", "online_moves", "lichess_opening_explorer", key="player_name", default="")
    set_config_default(CONFIG, "engine", "online_moves", "lichess_opening_explorer", key="sort", default="winrate")
    set_config_default(CONFIG, "engine", "online_moves", "lichess_opening_explorer", key="min_games", default=10)
    set_config_default(CONFIG, "engine", "lichess_bot_tbs", "syzygy", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "lichess_bot_tbs", "syzygy", key="max_pieces", default=7)
    set_config_default(CONFIG, "engine", "lichess_bot_tbs", "syzygy", key="move_quality", default="best")
    set_config_default(CONFIG, "engine", "lichess_bot_tbs", "gaviota", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "lichess_bot_tbs", "gaviota", key="max_pieces", default=5)
    set_config_default(CONFIG, "engine", "lichess_bot_tbs", "gaviota", key="move_quality", default="best")
    set_config_default(CONFIG, "engine", "lichess_bot_tbs", "gaviota", key="min_dtm_to_consider_as_wdl_1", default=120)
    set_config_default(CONFIG, "engine", "polyglot", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "polyglot", key="max_depth", default=8)
    set_config_default(CONFIG, "engine", "polyglot", key="selection", default="weighted_random")
    set_config_default(CONFIG, "engine", "polyglot", key="min_weight", default=1)
    set_config_default(CONFIG, "engine", "polyglot", key="normalization", default="none")
    set_config_default(CONFIG, "engine", "polyglot", key="avoid_moves", default=[], force_empty_values=True)
    set_config_default(CONFIG, "engine", "polyglot", key="book_exit_lockout_plies", default=0)
    set_config_default(CONFIG, "engine", "polyglot", key="opponent_selection", default={}, force_empty_values=True)
    set_config_default(CONFIG, "engine", "shallow_search_guard", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "shallow_search_guard", key="speeds", default=["bullet"], force_empty_values=True)
    change_value_to_list(CONFIG, "engine", "shallow_search_guard", key="speeds")
    set_config_default(CONFIG, "engine", "shallow_search_guard", key="min_depth", default=10)
    set_config_default(CONFIG, "engine", "shallow_search_guard", key="high_rated_bot_min_depth", default=10)
    set_config_default(CONFIG, "engine", "shallow_search_guard", key="high_rated_bot_min_rating", default=3000)
    set_config_default(CONFIG, "engine", "shallow_search_guard", key="extra_movetime_ms", default=500)
    set_config_default(CONFIG, "engine", "shallow_search_guard", key="min_clock_ms", default=15000)
    set_config_default(CONFIG, "engine", "shallow_search_guard", key="min_ply", default=8)
    set_config_default(CONFIG, "engine", key="repetition_guard_use_previous_score", default=False)
    set_config_default(CONFIG, "engine", "repetition_guard", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "repetition_guard", key="speeds", default=["bullet", "blitz"],
                       force_empty_values=True)
    change_value_to_list(CONFIG, "engine", "repetition_guard", key="speeds")
    set_config_default(CONFIG, "engine", "repetition_guard", key="min_rating_gap", default=0)
    set_config_default(CONFIG, "engine", "repetition_guard", key="avoid_opponent_immediate_claim", default=False)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="winning_mate_clock_threshold_ms", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="winning_mate_clock_ms", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="winning_score_threshold_cp", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="winning_score_clock_threshold_ms", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="winning_score_clock_ms", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="equal_simplified_score_threshold_cp", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="equal_simplified_piece_threshold", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="equal_simplified_clock_threshold_ms", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="equal_simplified_clock_ms", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="clock_pressure_own_clock_threshold_ms", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="clock_pressure_opponent_clock_threshold_ms", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="clock_pressure_min_ply", default=0)
    set_config_default(CONFIG, "engine", "bullet_time_management", key="clock_pressure_movetime_ms", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="winning_mate_clock_threshold_ms", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="winning_mate_clock_ms", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="winning_score_threshold_cp", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="winning_score_clock_threshold_ms", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="winning_score_clock_ms", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="equal_simplified_score_threshold_cp", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="equal_simplified_piece_threshold", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="equal_simplified_clock_threshold_ms", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="equal_simplified_clock_ms", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="clock_pressure_own_clock_threshold_ms", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="clock_pressure_opponent_clock_threshold_ms", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="clock_pressure_min_ply", default=0)
    set_config_default(CONFIG, "engine", "blitz_time_management", key="clock_pressure_movetime_ms", default=0)
    set_config_default(CONFIG, "engine", "rating_control", key="enabled", default=False)
    set_config_default(CONFIG, "engine", "rating_control", key="admins", default=[], force_empty_values=True)
    change_value_to_list(CONFIG, "engine", "rating_control", key="admins")
    set_config_default(CONFIG, "engine", "rating_control", key="min_elo", default=1320)
    set_config_default(CONFIG, "engine", "rating_control", key="max_elo", default=3190)
    set_config_default(CONFIG, "challenge", key="concurrency", default=1)
    set_config_default(CONFIG, "challenge", key="games_reserved_for_humans", default=0)
    set_config_default(CONFIG, "challenge", key="sort_by", default="best")
    set_config_default(CONFIG, "challenge", key="preference", default="none")
    set_config_default(CONFIG, "challenge", key="accept_bot", default=False)
    set_config_default(CONFIG, "challenge", key="only_bot", default=False)
    set_config_default(CONFIG, "challenge", key="max_increment", default=180)
    set_config_default(CONFIG, "challenge", key="min_increment", default=0)
    set_config_default(CONFIG, "challenge", key="max_base", default=math.inf)
    set_config_default(CONFIG, "challenge", key="min_base", default=0)
    set_config_default(CONFIG, "challenge", key="max_days", default=math.inf)
    set_config_default(CONFIG, "challenge", key="min_days", default=1)
    set_config_default(CONFIG, "challenge", key="block_list", default=[], force_empty_values=True)
    set_config_default(CONFIG, "challenge", key="online_block_list", default=[], force_empty_values=True)
    set_config_default(CONFIG, "challenge", key="allow_list", default=[], force_empty_values=True)
    set_config_default(CONFIG, "challenge", key="always_allow_users", default=[], force_empty_values=True)
    change_value_to_list(CONFIG, "challenge", key="always_allow_users")
    set_config_default(CONFIG, "challenge", key="min_rating", default=0, force_empty_values=True)
    set_config_default(CONFIG, "challenge", key="max_rating", default=4000, force_empty_values=True)
    set_config_default(CONFIG, "challenge", key="rating_difference", default=None)
    set_config_default(CONFIG, "challenge", key="max_simultaneous_games_per_user", default=5)
    set_config_default(CONFIG, "correspondence", key="checkin_period", default=600)
    set_config_default(CONFIG, "correspondence", key="move_time", default=60, force_empty_values=True)
    set_config_default(CONFIG, "correspondence", key="disconnect_time", default=300)
    set_config_default(CONFIG, "matchmaking", key="challenge_timeout", default=30, force_empty_values=True)
    CONFIG["matchmaking"]["challenge_timeout"] = max(CONFIG["matchmaking"]["challenge_timeout"], 1)
    set_config_default(CONFIG, "matchmaking", key="decline_cooldown_minutes", default=360, force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="outgoing_challenge_cooldown_minutes", default=720,
                       force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="draw_cooldown_minutes", default=0, force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="try_overrides_on_empty_pool", default=False, force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="legacy_unknown_cooldown_max_minutes", default=0,
                       force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="dynamic_nobot_cooldown_max_minutes", default=0,
                       force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="block_list", default=[], force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="online_block_list", default=[], force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="include_challenge_block_list", default=False, force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="state_file", default="runtime_state/matchmaking_state.json",
                       force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="challenge_decliner_file_name", default=False, force_empty_values=True)
    default_filter = (CONFIG.get("matchmaking") or {}).get("delay_after_decline") or FilterType.NONE.value
    set_config_default(CONFIG, "matchmaking", key="challenge_filter", default=default_filter, force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="allow_matchmaking", default=False)
    set_config_default(CONFIG, "matchmaking", key="challenge_initial_time", default=[None], force_empty_values=True)
    change_value_to_list(CONFIG, "matchmaking", key="challenge_initial_time")
    set_config_default(CONFIG, "matchmaking", key="challenge_increment", default=[None], force_empty_values=True)
    change_value_to_list(CONFIG, "matchmaking", key="challenge_increment")
    set_config_default(CONFIG, "matchmaking", key="challenge_days", default=[None], force_empty_values=True)
    change_value_to_list(CONFIG, "matchmaking", key="challenge_days")
    set_config_default(CONFIG, "matchmaking", key="opponent_min_rating", default=600, force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="opponent_max_rating", default=4000, force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="preferred_opponent_min_rating", default=0, force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="rating_preference", default="none")
    set_config_default(CONFIG, "matchmaking", key="challenge_variant", default="random")
    set_config_default(CONFIG, "matchmaking", key="challenge_mode", default="random")
    set_config_default(CONFIG, "matchmaking", key="overrides", default={}, force_empty_values=True)
    set_config_default(CONFIG, "matchmaking", key="override_weights", default={}, force_empty_values=True)
    for override_config in CONFIG["matchmaking"]["overrides"].values():
        for parameter in ["challenge_initial_time", "challenge_increment", "challenge_days"]:
            if parameter in override_config:
                set_config_default(override_config, key=parameter, default=[None], force_empty_values=True)
                change_value_to_list(override_config, key=parameter)

    for section in ["engine", "correspondence"]:
        for ponder in ["ponder", "uci_ponder"]:
            set_config_default(CONFIG, section, key=ponder, default=False)

    for greeting in ["hello", "goodbye"]:
        for target in ["", "_spectators"]:
            set_config_default(CONFIG, "greeting", key=greeting + target, default="", force_empty_values=True)


def process_block_list(CONFIG: CONFIG_DICT_TYPE) -> None:
    """
    Retrieve online block lists and copy over challenge blocklist if necessary.

    :param CONFIG: The bot's config.
    """
    if CONFIG["matchmaking"]["include_challenge_block_list"]:
        CONFIG["matchmaking"]["block_list"].extend(CONFIG["challenge"]["block_list"])
        CONFIG["matchmaking"]["online_block_list"].extend(CONFIG["challenge"]["online_block_list"])


def log_config(CONFIG: CONFIG_DICT_TYPE, alternate_log_function: Callable[[str], Any] | None = None) -> None:
    """
    Log the config to make debugging easier.

    :param CONFIG: The bot's config.
    """
    logger_config = CONFIG.copy()
    logger_config["token"] = "logger"  # noqa: S105 (Possible hardcoded password)
    destination = alternate_log_function or logger.debug
    destination(f"Config:\n{yaml.dump(logger_config, sort_keys=False)}")
    destination("====================")


def validate_matchmaking_override_weights(matchmaking: CONFIG_DICT_TYPE) -> None:
    """Validate optional weights for choosing matchmaking overrides."""
    override_weights = matchmaking.get("override_weights") or {}
    config_assert(isinstance(override_weights, dict), "`matchmaking:override_weights` must be a dictionary.")
    override_names = set((matchmaking.get("overrides") or {}).keys())
    valid_override_weight_names = override_names | {"default"}
    config_assert(all(name in valid_override_weight_names for name in override_weights),
                  "`matchmaking:override_weights` can only contain `default` or configured override names.")
    config_assert(all(isinstance(weight, (int, float)) and not isinstance(weight, bool) and weight >= 0
                      for weight in override_weights.values()),
                  "`matchmaking:override_weights` values must be non-negative numbers.")
    if override_weights:
        effective_weights = [override_weights.get("default", 1)]
        effective_weights.extend(override_weights.get(name, 1) for name in override_names)
        config_assert(any(weight > 0 for weight in effective_weights),
                      "`matchmaking:override_weights` must leave at least one selectable matchmaking configuration.")


def validate_config(CONFIG: CONFIG_DICT_TYPE) -> None:
    """Check if the config is valid."""
    check_config_section(CONFIG, "token", str)
    check_config_section(CONFIG, "url", str)
    check_config_section(CONFIG, "engine", dict)
    check_config_section(CONFIG, "challenge", dict)
    check_config_section(CONFIG, "dir", str, "engine")
    check_config_section(CONFIG, "name", str, "engine")

    config_assert(os.path.isdir(CONFIG["engine"]["dir"]),
                  f'Your engine directory `{CONFIG["engine"]["dir"]}` is not a directory.')

    working_dir = CONFIG["engine"].get("working_dir")
    config_assert(not working_dir or os.path.isdir(working_dir),
                  f"Your engine's working directory `{working_dir}` is not a directory.")

    engine = os.path.join(CONFIG["engine"]["dir"], CONFIG["engine"]["name"])
    config_assert(os.path.isfile(engine) or CONFIG["engine"]["protocol"] == "homemade",
                  f"The engine {engine} file does not exist.")
    config_assert(os.access(engine, os.X_OK) or CONFIG["engine"]["protocol"] == "homemade",
                  f"The engine {engine} doesn't have execute (x) permission. Try: chmod +x {engine}")

    endgame_engine = CONFIG["engine"].get("endgame_engine") or {}
    if endgame_engine.get("enabled"):
        endgame_engine_path = os.path.join(endgame_engine["dir"], endgame_engine["name"])
        config_assert(os.path.isdir(endgame_engine["dir"]),
                      f'Your endgame engine directory `{endgame_engine["dir"]}` is not a directory.')
        endgame_working_dir = endgame_engine.get("working_dir")
        config_assert(not endgame_working_dir or os.path.isdir(endgame_working_dir),
                      f"Your endgame engine's working directory `{endgame_working_dir}` is not a directory.")
        config_assert(os.path.isfile(endgame_engine_path),
                      f"The endgame engine {endgame_engine_path} file does not exist.")
        config_assert(os.access(endgame_engine_path, os.X_OK),
                      f"The endgame engine {endgame_engine_path} doesn't have execute (x) permission. "
                      f"Try: chmod +x {endgame_engine_path}")
        config_assert(endgame_engine["max_pieces"] > 0,
                      "engine:endgame_engine:max_pieces must be greater than 0.")
        config_assert(endgame_engine["queenless_max_pieces"] >= 0,
                      "engine:endgame_engine:queenless_max_pieces must be greater than or equal to 0.")

    draw_or_resign = CONFIG["engine"].get("draw_or_resign") or {}
    config_assert(draw_or_resign["offer_draw_rating_gap_limit"] >= 0,
                  "engine:draw_or_resign:offer_draw_rating_gap_limit must be greater than or equal to 0.")

    if CONFIG["engine"]["protocol"] == "xboard":
        for section, subsection in (("online_moves", "online_egtb"),
                                    ("lichess_bot_tbs", "syzygy"),
                                    ("lichess_bot_tbs", "gaviota")):
            online_section = (CONFIG["engine"].get(section) or {}).get(subsection) or {}
            config_assert(online_section.get("move_quality") != "suggest" or not online_section.get("enabled"),
                          f"XBoard engines can't be used with `move_quality` set to `suggest` in {subsection}.")

    config_warn(CONFIG["challenge"]["concurrency"] > 0, "With challenge.concurrency set to 0, the bot won't accept or create "
                                                        "any challenges.")

    config_assert(0 <= CONFIG["challenge"]["games_reserved_for_humans"] <= CONFIG["challenge"]["concurrency"],
                  "challenge.games_reserved_for_humans must be between 0 and challenge.concurrency.")

    config_warn(CONFIG["challenge"]["games_reserved_for_humans"] == 0
                or CONFIG["challenge"]["preference"] == "human",
                'challenge.games_reserved_for_humans reserves slots for humans, but challenge.preference is not '
                '"human", so human challenges may be stalled behind bot challenges in the queue. Set '
                'challenge.preference to "human" to prioritize human challengers.')

    config_assert(CONFIG["challenge"]["sort_by"] in ["best", "first"], "challenge.sort_by can be either `first` or `best`.")
    config_assert(CONFIG["challenge"]["preference"] in ["none", "human", "bot"],
                  "challenge.preference should be `none`, `human`, or `bot`.")

    min_max_template = ("challenge.max_{setting} < challenge.min_{setting} will result "
                        "in no {game_type} challenges being accepted.")
    for setting in ["increment", "base", "days"]:
        game_type = "correspondence" if setting == "days" else "real-time"
        config_warn(CONFIG["challenge"][f"min_{setting}"] <= CONFIG["challenge"][f"max_{setting}"],
                    min_max_template.format(setting=setting, game_type=game_type))

    config_warn(CONFIG["challenge"]["min_rating"] <= CONFIG["challenge"]["max_rating"],
                "challenge.max_rating < challenge.min_rating will result in no challenges being accepted.")
    config_warn(CONFIG["challenge"].get("rating_difference") is None
                or CONFIG["challenge"].get("rating_difference") >= 0,
                "challenge.rating_difference < 0 will result in no challenges being accepted.")

    matchmaking = CONFIG["matchmaking"]
    matchmaking_enabled = matchmaking["allow_matchmaking"]

    if matchmaking_enabled:
        config_warn(matchmaking["opponent_min_rating"] <= matchmaking["opponent_max_rating"],
                    "matchmaking.opponent_max_rating < matchmaking.opponent_min_rating will result in "
                    "no challenges being created.")
        config_warn(matchmaking.get("opponent_rating_difference") is None
                    or matchmaking.get("opponent_rating_difference") >= 0,
                    "matchmaking.opponent_rating_difference < 0 will result in no challenges being created.")
        config_warn(matchmaking.get("preferred_opponent_min_rating", 0) >= 0,
                    "matchmaking.preferred_opponent_min_rating < 0 will disable the high-rated preference pool.")
        max_games_per_day = 100
        game_timeout = minutes(matchmaking["challenge_timeout"])
        config_warn(game_timeout*max_games_per_day >= days(1),
                    f"A bot is only allowed to play {max_games_per_day} games per day against other bots. Please check your "
                    "config file to make sure your bot won't use up all its allotted games quickly.")

    pgn_directory = CONFIG["pgn_directory"]
    in_docker = os.environ.get("LICHESS_BOT_DOCKER")
    config_warn(not pgn_directory or not in_docker,
                f"Games will be saved to '{pgn_directory}', please ensure this folder is in a mounted "
                "volume; Using the Docker's container internal file system will prevent "
                "you accessing the saved files and can lead to disk "
                "saturation.")

    valid_pgn_grouping_options = ["game", "opponent", "all"]
    config_pgn_choice = CONFIG["pgn_file_grouping"]
    config_assert(config_pgn_choice in valid_pgn_grouping_options,
                  f"The `pgn_file_grouping` choice of `{config_pgn_choice}` is not valid. "
                  f"Please choose from {valid_pgn_grouping_options}.")

    resource_monitor = CONFIG["resource_monitor"]
    config_assert(resource_monitor["sample_period"] > 0, "`resource_monitor:sample_period` must be greater than 0.")
    config_assert(resource_monitor["idle_sample_period"] > 0,
                  "`resource_monitor:idle_sample_period` must be greater than 0.")

    arena = CONFIG["arena"]
    config_assert(arena["scan_period"] > 0, "`arena:scan_period` must be greater than 0.")
    config_assert(arena["pair_period"] > 0, "`arena:pair_period` must be greater than 0.")
    config_assert(arena["error_period"] > 0, "`arena:error_period` must be greater than 0.")
    config_assert(arena["team_check_period"] > 0, "`arena:team_check_period` must be greater than 0.")
    config_assert(arena["max_tournaments"] > 0, "`arena:max_tournaments` must be greater than 0.")
    config_warn(arena["min_base"] <= arena["max_base"],
                "arena.max_base < arena.min_base will result in no arenas being joined.")
    config_warn(arena["min_increment"] <= arena["max_increment"],
                "arena.max_increment < arena.min_increment will result in no arenas being joined.")
    valid_arena_statuses = ["created", "started", "finished"]
    config_assert(all(status in valid_arena_statuses for status in arena["statuses"]),
                  f"`arena:statuses` must only contain {valid_arena_statuses}.")
    config_assert(all(mode in ["rated", "casual"] for mode in arena["rated_modes"]),
                  "`arena:rated_modes` must only contain ['rated', 'casual'].")

    def has_valid_list(name: str) -> bool:
        entries = matchmaking.get(name)
        return isinstance(entries, list) and entries[0] is not None
    matchmaking_has_values = (has_valid_list("challenge_initial_time")
                              and has_valid_list("challenge_increment")
                              or has_valid_list("challenge_days"))
    config_assert(not matchmaking_enabled or matchmaking_has_values,
                  "The time control to challenge other bots is not set. Either lists of challenge_initial_time and "
                  "challenge_increment is required, or a list of challenge_days, or both.")

    filter_option = "challenge_filter"
    filter_type = matchmaking.get(filter_option)
    config_assert(filter_type is None or filter_type in FilterType.__members__.values(),
                  f"{filter_type} is not a valid value for {filter_option} (formerly delay_after_decline) parameter. "
                  f"Choices are: {', '.join(FilterType)}.")

    config_assert(matchmaking.get("rating_preference") in ["none", "high", "low"],
                  f"{matchmaking.get('rating_preference')} is not a valid `matchmaking:rating_preference` option. "
                  f"Valid options are 'none', 'high', or 'low'.")

    validate_matchmaking_override_weights(matchmaking)

    selection_choices = {"polyglot": ["weighted_random", "uniform_random", "best_move"],
                         "chessdb_book": ["all", "good", "best"],
                         "lichess_cloud_analysis": ["good", "best"],
                         "online_egtb": ["best", "suggest"]}
    for db_name, valid_selections in selection_choices.items():
        is_online = db_name != "polyglot"
        db_section = (CONFIG["engine"].get("online_moves") or {}) if is_online else CONFIG["engine"]
        db_config = db_section.get(db_name) or {}
        select_key = "selection" if db_name == "polyglot" else "move_quality"
        valid_selection_choices = tuple(valid_selections)

        def validate_selection(section: CONFIG_DICT_TYPE,
                               select: str,
                               select_key: str = select_key,
                               valid_selections: tuple[str, ...] = valid_selection_choices) -> None:
            selection = section.get(select_key)
            config_assert(selection in valid_selections,
                          f"`{selection}` is not a valid `engine:{select}` value. "
                          f"Please choose from {valid_selections}.")

        select = f"{'online_moves:' if is_online else ''}{db_name}:{select_key}"
        validate_selection(db_config, select)

    polyglot_section = CONFIG["engine"].get("polyglot") or {}
    config_assert(polyglot_section.get("normalization") in ["none", "max", "sum"],
                  f"`{polyglot_section.get('normalization')}` is not a valid choice for "
                  f"`engine:polyglot:normalization`. Please choose from ['none', 'max', 'sum'].")
    validate_polyglot_max_depth_by_speed(polyglot_section, "engine:polyglot")
    book_exit_lockout_plies = polyglot_section.get("book_exit_lockout_plies", 0)
    config_assert(isinstance(book_exit_lockout_plies, int) and not isinstance(book_exit_lockout_plies, bool)
                  and book_exit_lockout_plies >= 0,
                  "`engine:polyglot:book_exit_lockout_plies` must be a non-negative integer.")
    opponent_selection = polyglot_section.get("opponent_selection") or {}
    config_assert(isinstance(opponent_selection, dict),
                  "`engine:polyglot:opponent_selection` must be a dictionary.")
    for opponent_key, opponent_cfg in opponent_selection.items():
        config_assert(opponent_key in ["human", "bot"],
                      f"`{opponent_key}` is not a valid `engine:polyglot:opponent_selection` key. "
                      "Please choose from ['human', 'bot'].")
        config_assert(isinstance(opponent_cfg, dict),
                      f"`engine:polyglot:opponent_selection:{opponent_key}` must be a dictionary.")
        selection = opponent_cfg.get("selection", polyglot_section.get("selection"))
        config_assert(selection in selection_choices["polyglot"],
                      f"`{selection}` is not a valid "
                      f"`engine:polyglot:opponent_selection:{opponent_key}:selection` value. "
                      f"Please choose from {selection_choices['polyglot']}.")
        normalization = opponent_cfg.get("normalization", polyglot_section.get("normalization"))
        config_assert(normalization in ["none", "max", "sum"],
                      f"`{normalization}` is not a valid choice for "
                      f"`engine:polyglot:opponent_selection:{opponent_key}:normalization`. "
                      "Please choose from ['none', 'max', 'sum'].")
        validate_polyglot_max_depth_by_speed(opponent_cfg, f"engine:polyglot:opponent_selection:{opponent_key}")
        validate_polyglot_color_selection(opponent_cfg,
                                          f"engine:polyglot:opponent_selection:{opponent_key}",
                                          selection_choices["polyglot"],
                                          selection,
                                          normalization)
        book_exit_lockout_plies = opponent_cfg.get("book_exit_lockout_plies",
                                                   polyglot_section.get("book_exit_lockout_plies", 0))
        config_assert(isinstance(book_exit_lockout_plies, int) and not isinstance(book_exit_lockout_plies, bool)
                      and book_exit_lockout_plies >= 0,
                      f"`engine:polyglot:opponent_selection:{opponent_key}:book_exit_lockout_plies` "
                      "must be a non-negative integer.")

    shallow_search_guard = CONFIG["engine"].get("shallow_search_guard") or {}
    config_assert(all(speed in VALID_SPEEDS for speed in shallow_search_guard.get("speeds", [])),
                  f"`engine:shallow_search_guard:speeds` must only contain {VALID_SPEEDS}.")
    shallow_search_guard_numeric_keys = [
        "min_depth", "high_rated_bot_min_depth", "high_rated_bot_min_rating",
        "extra_movetime_ms", "min_clock_ms", "min_ply",
    ]
    for key in shallow_search_guard_numeric_keys:
        config_assert(shallow_search_guard.get(key, 0) >= 0,
                      f"`engine:shallow_search_guard:{key}` must be non-negative.")

    repetition_guard = CONFIG["engine"].get("repetition_guard") or {}
    config_assert(all(speed in VALID_SPEEDS for speed in repetition_guard.get("speeds", [])),
                  f"`engine:repetition_guard:speeds` must only contain {VALID_SPEEDS}.")
    config_assert(isinstance(repetition_guard.get("min_rating_gap", 0), int),
                  "`engine:repetition_guard:min_rating_gap` must be an integer.")

    bullet_time_management = CONFIG["engine"].get("bullet_time_management") or {}
    for key in ["winning_mate_clock_threshold_ms", "winning_mate_clock_ms",
                "winning_score_threshold_cp", "winning_score_clock_threshold_ms", "winning_score_clock_ms",
                "equal_simplified_score_threshold_cp", "equal_simplified_piece_threshold",
                "equal_simplified_clock_threshold_ms", "equal_simplified_clock_ms",
                "clock_pressure_own_clock_threshold_ms", "clock_pressure_opponent_clock_threshold_ms",
                "clock_pressure_min_ply", "clock_pressure_movetime_ms"]:
        config_assert(bullet_time_management.get(key, 0) >= 0,
                      f"`engine:bullet_time_management:{key}` must be non-negative.")

    blitz_time_management = CONFIG["engine"].get("blitz_time_management") or {}
    for key in ["winning_mate_clock_threshold_ms", "winning_mate_clock_ms",
                "winning_score_threshold_cp", "winning_score_clock_threshold_ms", "winning_score_clock_ms",
                "equal_simplified_score_threshold_cp", "equal_simplified_piece_threshold",
                "equal_simplified_clock_threshold_ms", "equal_simplified_clock_ms",
                "clock_pressure_own_clock_threshold_ms", "clock_pressure_opponent_clock_threshold_ms",
                "clock_pressure_min_ply", "clock_pressure_movetime_ms"]:
        config_assert(blitz_time_management.get(key, 0) >= 0,
                      f"`engine:blitz_time_management:{key}` must be non-negative.")

    rating_control = CONFIG["engine"].get("rating_control") or {}
    config_assert(rating_control.get("min_elo", 0) <= rating_control.get("max_elo", 0),
                  "`engine:rating_control:min_elo` must be less than or equal to "
                  "`engine:rating_control:max_elo`.")

    lichess_tbs_config = CONFIG["engine"].get("lichess_bot_tbs") or {}
    quality_selections = ["best", "suggest"]
    for tb in ["syzygy", "gaviota"]:
        selection = (lichess_tbs_config.get(tb) or {}).get("move_quality")
        config_assert(selection in quality_selections,
                      f"`{selection}` is not a valid choice for `engine:lichess_bot_tbs:{tb}:move_quality`. "
                      f"Please choose from {quality_selections}.")

    explorer_choices = {"source": ["lichess", "masters", "player"],
                        "sort": ["winrate", "games_played"]}
    explorer_config = (CONFIG["engine"].get("online_moves") or {}).get("lichess_opening_explorer")
    if explorer_config:
        for parameter, choice_list in explorer_choices.items():
            explorer_choice = explorer_config.get(parameter)
            config_assert(explorer_choice in choice_list,
                          f"`{explorer_choice}` is not a valid"
                          f" `engine:online_moves:lichess_opening_explorer:{parameter}`"
                          f" value. Please choose from {choice_list}.")


def load_config(config_file: str) -> Configuration:
    """
    Read the config.

    :param config_file: The filename of the config (usually `config.yml`).
    :return: A `Configuration` object containing the config.
    """
    with open(config_file) as stream:
        try:
            CONFIG = yaml.safe_load(stream)
        except Exception:
            logger.exception("There appears to be a syntax problem with your config.yml")
            raise

    log_config(CONFIG)

    if "LICHESS_BOT_TOKEN" in os.environ:
        CONFIG["token"] = os.environ["LICHESS_BOT_TOKEN"]

    insert_default_values(CONFIG)
    process_block_list(CONFIG)
    log_config(CONFIG)
    validate_config(CONFIG)

    return Configuration(CONFIG)
