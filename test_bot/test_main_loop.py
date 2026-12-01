"""Tests for starting games after a challenge or repeated event."""

from typing import cast
from unittest.mock import Mock

import pytest

from lib import lichess_bot
from lib.lichess_types import ActiveGames


@pytest.mark.parametrize("queued", [False, True])
def test_start_game_thread__starts_one_worker_per_game(queued: bool) -> None:
    """A queued challenge starts once and a duplicate gameStart leaves the worker running."""
    game_id = "game123"
    active_games = ActiveGames([], [])
    if queued:
        active_games.add_queued_game(game_id, "opponent")
    pool = Mock()
    play_game_args = cast(lichess_bot.PlayGameArgsType, {})

    lichess_bot.start_game_thread(active_games, game_id, "opponent", play_game_args, pool)
    lichess_bot.start_game_thread(active_games, game_id, "opponent", play_game_args, pool)

    assert active_games.has_active_process(game_id)
    assert active_games.opponent_name(game_id) == "opponent"
    assert pool.apply_async.call_count == 1
