"""Tests for engine time-management helpers."""

from datetime import timedelta

import chess
import chess.engine

from lib.config import Configuration
from lib.engine_wrapper import EngineWrapper, apply_bullet_time_management
from lib.lichess_types import GameEventType
from lib.model import Game
from lib.timer import Timer
from typing import cast
from lib.engine_wrapper import FillerEngine, submit_move_or_accept_draw


def draw_or_resign_cfg() -> Configuration:
    """Create a disabled draw/resign config for EngineWrapper tests."""
    return Configuration({
        "offer_draw_enabled": False,
        "offer_draw_moves": 5,
        "offer_draw_score": 0,
        "offer_draw_pieces": 10,
        "resign_enabled": False,
        "resign_moves": 3,
        "resign_score": -1000,
    })


def bullet_game(clock_ms: int = 60000) -> Game:
    """Create a bullet game where the bot is white and has clock_ms remaining."""
    game_event: GameEventType = {
        "id": "guard001",
        "variant": {"key": "standard", "name": "Standard", "short": "Std"},
        "clock": {"initial": 60000, "increment": 0},
        "speed": "bullet",
        "perf": {"name": "Bullet"},
        "rated": True,
        "createdAt": 1600000000000,
        "white": {"id": "bo", "name": "bo", "title": "BOT", "rating": 3000},
        "black": {"id": "alice", "name": "Alice", "title": None, "rating": 2500},
        "initialFen": "startpos",
        "type": "gameFull",
        "state": {
            "type": "gameState",
            "moves": "",
            "wtime": clock_ms,
            "btime": clock_ms,
            "winc": 0,
            "binc": 0,
            "status": "started",
        },
    }
    return Game(game_event, "bo", "https://lichess.org", timedelta(seconds=60))


def fast_game(speed: str, initial_ms: int, clock_ms: int) -> Game:
    """Create a realtime game with the bot as white."""
    game_event: GameEventType = {
        "id": f"{speed}001",
        "variant": {"key": "standard", "name": "Standard", "short": "Std"},
        "clock": {"initial": initial_ms, "increment": 0},
        "speed": speed,
        "perf": {"name": speed.title()},
        "rated": True,
        "createdAt": 1600000000000,
        "white": {"id": "bo", "name": "bo", "title": "BOT", "rating": 3000},
        "black": {"id": "alice", "name": "Alice", "title": None, "rating": 2500},
        "initialFen": "startpos",
        "type": "gameFull",
        "state": {
            "type": "gameState",
            "moves": "",
            "wtime": clock_ms,
            "btime": clock_ms,
            "winc": 0,
            "binc": 0,
            "status": "started",
        },
    }
    return Game(game_event, "bo", "https://lichess.org", timedelta(seconds=60))


def repetition_draw_board() -> chess.Board:
    """Recreate the YDxZJH1Q position where Kd2-e1 allows a repetition draw claim."""
    board = chess.Board()
    for move in [
        "e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "g8f6", "e1g1", "f6e4",
        "f1e1", "e4d6", "f3e5", "f8e7", "b5f1", "c6e5", "e1e5", "e8g8",
        "d2d4", "d6e8", "d4d5", "d7d6", "e5e1", "e7g5", "b1c3", "g5c1",
        "a1c1", "c8f5", "d1f3", "f5g6", "c3e2", "e8f6", "e2d4", "f8e8",
        "f3b3", "a8b8", "e1e8", "d8e8", "c2c4", "a7a6", "h2h3", "c7c5",
        "d5c6", "b7c6", "b3a3", "c6c5", "d4e2", "e8e5", "a3a6", "f6e4",
        "c1d1", "h7h5", "b2b3", "b8e8", "a6c6", "e4f2", "g1f2", "e5e3",
        "f2e1", "e3g3", "e1d2", "g3e3", "d2e1", "e3g3", "e1d2", "g3g5",
        "d2e1", "g5h4", "e1d2", "h4g5",
    ]:
        board.push_uci(move)
    return board


def mzn_bgmqz_depth_eleven_miss_board() -> chess.Board:
    """Recreate the MznBGMQZ position before 35.Rd2 was accepted at shallow depth."""
    board = chess.Board()
    for move in [
        "d2d4", "g8f6", "c2c4", "e7e6", "b1c3", "f8b4", "e2e3", "e8g8",
        "f1d3", "d7d5", "a2a3", "d5c4", "d3c4", "b4c3", "b2c3", "c7c5",
        "c4d3", "d8c7", "g1e2", "b8c6", "e1g1", "e6e5", "e2g3", "c8e6",
        "f2f4", "e5d4", "c3d4", "a8d8", "a1b1", "a7a6", "h2h3", "h7h6",
        "c1b2", "c5d4", "e3e4", "f6d7", "d1c2", "d8c8", "e4e5", "c7a5",
        "c2e2", "d7c5", "g3h5", "c5d3", "e2d3", "g8h8", "d3g3", "f8g8",
        "f4f5", "e6c4", "f1e1", "a5d2", "b2a1", "c6e7", "g3g4", "d4d3",
        "g1h2", "b7b5", "b1d1", "d2f2", "e5e6", "f7f6", "e1f1", "f2e2",
        "f1e1", "e2c2", "g4f4", "c4d5",
    ]:
        board.push_uci(move)
    return board


def dtw5meie_threefold_board() -> chess.Board:
    """Recreate DTw5MeIe after 18...Qg3+ where Lichess finished the game as a draw."""
    board = chess.Board()
    for move in [
        "e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "g8f6", "d2d3", "f8c5",
        "b1d2", "e8g8", "b5c6", "b7c6", "f3e5", "f8e8", "e5f3", "d7d5",
        "e1g1", "c8g4", "h2h3", "g4h5", "e4e5", "e8e5", "g2g4", "f6g4",
        "f3e5", "d8h4", "h3g4", "h4g3", "g1h1", "g3h3", "h1g1", "h3g3",
        "g1h1", "g3h3", "h1g1", "h3g3",
    ]:
        board.push_uci(move)
    return board


class FakeEngine:
    """Engine protocol that returns predetermined depths."""

    id = {"name": "FakeEngine"}

    def __init__(self) -> None:
        self.calls: list[chess.engine.Limit] = []
        self._results = [
            chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, {
                "depth": 4,
                "score": chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE),
            }),
            chess.engine.PlayResult(chess.Move.from_uci("d2d4"), None, {
                "depth": 14,
                "score": chess.engine.PovScore(chess.engine.Cp(25), chess.WHITE),
            }),
        ]

    def play(self,
             board: chess.Board,
             limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        self.calls.append(limit)
        return self._results.pop(0)


class PonderRecordingFakeEngine:
    """Engine protocol that records whether play was allowed to ponder."""

    id = {"name": "PonderRecordingFakeEngine"}

    def __init__(self) -> None:
        self.ponder_calls: list[bool] = []

    def play(self,
             board: chess.Board,
             limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        self.ponder_calls.append(ponder)
        return chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, {
            "depth": 12,
            "score": chess.engine.PovScore(chess.engine.Cp(0), board.turn),
        })


class WorseFollowUpFakeEngine:
    """Engine protocol whose follow-up search is shallower than the original result."""

    id = {"name": "WorseFollowUpFakeEngine"}

    def __init__(self) -> None:
        self.calls: list[chess.engine.Limit] = []
        self._results = [
            chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, {
                "depth": 8,
                "score": chess.engine.PovScore(chess.engine.Cp(20), chess.WHITE),
            }),
            chess.engine.PlayResult(chess.Move.from_uci("d2d4"), None, {
                "depth": 4,
                "score": chess.engine.PovScore(chess.engine.Cp(-20), chess.WHITE),
            }),
        ]

    def play(self,
             board: chess.Board,
             limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        self.calls.append(limit)
        return self._results.pop(0)


class DepthElevenThenThirteenFakeEngine:
    """Engine protocol that reproduces a high-rated bot tactical miss depth pattern."""

    id = {"name": "DepthElevenThenThirteenFakeEngine"}

    def __init__(self) -> None:
        self.calls: list[chess.engine.Limit] = []
        self._results = [
            chess.engine.PlayResult(chess.Move.from_uci("d1d2"), None, {
                "depth": 11,
                "score": chess.engine.PovScore(chess.engine.Cp(-21), chess.WHITE),
            }),
            chess.engine.PlayResult(chess.Move.from_uci("f4d2"), None, {
                "depth": 13,
                "score": chess.engine.PovScore(chess.engine.Cp(-5), chess.WHITE),
            }),
        ]

    def play(self,
             board: chess.Board,
             limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        _ = board, info, ponder, draw_offered, root_moves
        self.calls.append(limit)
        return self._results.pop(0)


class NamedFakeEngine:
    """Engine protocol that records calls and returns one fixed move."""

    def __init__(self, name: str, move: str) -> None:
        self.id = {"name": name}
        self.calls = 0
        self.move = chess.Move.from_uci(move)

    def play(self,
             board: chess.Board,
             limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        self.calls += 1
        return chess.engine.PlayResult(self.move, None, {
            "depth": 12,
            "score": chess.engine.PovScore(chess.engine.Cp(0), board.turn),
        })


class PonderingNamedFakeEngine(NamedFakeEngine):
    """Engine protocol that records ping cleanup and can return a ponder move."""

    def __init__(self, name: str, move: str, ponder: str | None = None) -> None:
        """Initialize a fake engine with an optional ponder response."""
        super().__init__(name, move)
        self.ponder = chess.Move.from_uci(ponder) if ponder else None
        self.pings = 0

    def play(self,
             board: chess.Board,
             limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        """Record a search and return a configured move plus optional ponder."""
        _ = limit, info, ponder, draw_offered, root_moves
        self.calls += 1
        return chess.engine.PlayResult(self.move, self.ponder, {
            "depth": 12,
            "score": chess.engine.PovScore(chess.engine.Cp(0), board.turn),
        })

    def ping(self) -> None:
        """Record that a pending ponder search was stopped."""
        self.pings += 1


class RootMovesRecordingFakeEngine:
    """Engine protocol that records root move restrictions."""

    def __init__(self) -> None:
        """Initialize storage for root move calls."""
        self.id = {"name": "RootMovesRecordingFakeEngine"}
        self.root_move_calls: list[list[chess.Move] | None] = []

    def play(self,
             board: chess.Board,
             limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        """Record root moves and return the first legal allowed move."""
        _ = limit, info, ponder, draw_offered
        self.root_move_calls.append(root_moves)
        move = root_moves[0] if root_moves else next(iter(board.legal_moves))
        return chess.engine.PlayResult(move, None, {
            "depth": 8,
            "score": chess.engine.PovScore(chess.engine.Cp(20), board.turn),
        })


class MateFakeEngine:
    """Engine protocol that returns a forcing mate score."""

    id = {"name": "MateFakeEngine"}

    def play(self,
             board: chess.Board,
             limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        return chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, {
            "depth": 12,
            "score": chess.engine.PovScore(chess.engine.Mate(8), board.turn),
        })


class WinningScoreFakeEngine:
    """Engine protocol that returns a large positive centipawn score."""

    id = {"name": "WinningScoreFakeEngine"}

    def play(self,
             board: chess.Board,
             limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        return chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, {
            "depth": 12,
            "score": chess.engine.PovScore(chess.engine.Cp(900), board.turn),
        })


class DrawishFakeEngine:
    """Engine protocol that returns a near-equal score."""

    id = {"name": "DrawishFakeEngine"}

    def play(self,
             board: chess.Board,
             limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        return chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, {
            "depth": 20,
            "score": chess.engine.PovScore(chess.engine.Cp(10), board.turn),
        })


class GameFinishRaceEngineWrapper(EngineWrapper):
    """Engine wrapper whose search observes a game finish before returning a move."""

    def __init__(self, game: Game) -> None:
        super().__init__({}, draw_or_resign_cfg())
        self.game = game

    def search(self,
               board: chess.Board,
               time_limit: chess.engine.Limit,
               ponder: bool,
               draw_offered: bool,
               root_moves: chess.engine.PlayResult) -> chess.engine.PlayResult:
        self.game.state["status"] = "draw"
        return chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, {
            "depth": 12,
            "score": chess.engine.PovScore(chess.engine.Cp(0), board.turn),
        })


class MoveRecordingLichess:
    """Minimal Lichess fake that records move submissions."""

    def __init__(self) -> None:
        self.moves_made: list[str] = []
        self.resigns = 0

    def make_move(self, game_id: str, move: chess.engine.PlayResult) -> None:
        self.moves_made.append(move.move.uci())

    def resign(self, game_id: str) -> None:
        self.resigns += 1

    def abort(self, game_id: str) -> None:
        self.resigns += 1


def high_rated_draw_cfg() -> Configuration:
    """Create draw config that accepts stable equal positions from elite opponents."""
    return Configuration({
        "offer_draw_enabled": True,
        "offer_draw_moves": 10,
        "offer_draw_score": 0,
        "offer_draw_pieces": 10,
        "high_rated_accept_draw_enabled": True,
        "high_rated_accept_draw_min_rating": 3000,
        "high_rated_accept_draw_moves": 2,
        "high_rated_accept_draw_score": 25,
        "high_rated_accept_draw_pieces": 32,
        "high_rated_accept_draw_clock_pressure_enabled": False,
        "high_rated_accept_draw_clock_pressure_own_clock_ms": 30000,
        "high_rated_accept_draw_clock_pressure_opponent_clock_ms": 15000,
        "resign_enabled": False,
        "resign_moves": 3,
        "resign_score": -1000,
    })


def generic_draw_offer_cfg() -> Configuration:
    """Create draw config whose proactive offer rule triggers quickly."""
    return Configuration({
        "offer_draw_enabled": True,
        "offer_draw_moves": 2,
        "offer_draw_score": 25,
        "offer_draw_pieces": 6,
        "high_rated_accept_draw_enabled": True,
        "high_rated_accept_draw_min_rating": 3100,
        "high_rated_accept_draw_moves": 2,
        "high_rated_accept_draw_score": 25,
        "high_rated_accept_draw_pieces": 10,
        "resign_enabled": False,
        "resign_moves": 3,
        "resign_score": -1000,
    })


def high_rated_blitz_game(opponent_rating: int = 3060) -> Game:
    """Create a blitz game against a high-rated bot opponent."""
    game = fast_game("blitz", 180000, 120000)
    game.black.rating = opponent_rating
    game.black.title = "BOT"
    game.black.is_bot = True
    return game


def disabled_external_move_cfg() -> Configuration:
    """Create engine config that forces normal engine search."""
    return Configuration({
        "polyglot": {
            "enabled": False,
            "max_depth": 8,
            "selection": "weighted_random",
            "min_weight": 1,
            "normalization": "none",
            "opponent_selection": {},
        },
        "online_moves": {
            "online_egtb": {
                "enabled": False,
                "source": "lichess",
                "min_time": 20,
                "max_time": 10800,
                "max_pieces": 7,
                "move_quality": "best",
            },
            "max_out_of_book_moves": 1,
            "max_depth": 0,
            "chessdb_book": {
                "enabled": False,
                "min_time": 20,
                "max_time": 10800,
                "move_quality": "good",
                "min_depth": 20,
            },
            "lichess_cloud_analysis": {
                "enabled": False,
                "min_time": 20,
                "max_time": 10800,
                "move_quality": "best",
                "min_depth": 20,
                "min_knodes": 0,
                "max_score_difference": 50,
            },
            "lichess_opening_explorer": {
                "enabled": False,
                "min_time": 20,
                "max_time": 10800,
                "source": "masters",
                "player_name": "",
                "sort": "winrate",
                "min_games": 10,
            },
        },
        "draw_or_resign": draw_or_resign_cfg().config,
        "lichess_bot_tbs": {
            "syzygy": {"enabled": False},
            "gaviota": {"enabled": False},
        },
    })


def test_play_move__does_not_send_move_after_game_finishes_during_search() -> None:
    """A gameFinish racing with search completion must not produce a stale move POST."""
    game = bullet_game()
    wrapper = GameFinishRaceEngineWrapper(game)
    lichess = MoveRecordingLichess()

    wrapper.play_move(chess.Board(),
                      game,
                      lichess,
                      Timer(),
                      timedelta(milliseconds=100),
                      can_ponder=False,
                      is_correspondence=False,
                      correspondence_move_time=timedelta(),
                      engine_cfg=disabled_external_move_cfg(),
                      min_time=timedelta())

    assert lichess.moves_made == []
    assert lichess.resigns == 0


def test_submit_move__does_not_send_move_after_control_stream_finish() -> None:
    """A gameFinish seen by the account stream must suppress stale move POSTs."""
    game = bullet_game()
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    lichess = MoveRecordingLichess()

    wrapper.submit_move(chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None),
                        chess.Board(),
                        game,
                        lichess,
                        finished_game_ids=[game.id])

    assert lichess.moves_made == []
    assert lichess.resigns == 0


def test_submit_move__does_not_send_move_after_local_threefold_draw() -> None:
    """A started gameState can race with a server draw when the board is already a threefold repetition."""
    game = bullet_game()
    board = dtw5meie_threefold_board()
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    lichess = MoveRecordingLichess()

    wrapper.submit_move(chess.engine.PlayResult(chess.Move.from_uci("g1h1"), None),
                        board,
                        game,
                        lichess)

    assert board.is_repetition(3)
    assert lichess.moves_made == []
    assert lichess.resigns == 0


def test_search__uses_endgame_engine_under_piece_threshold() -> None:
    """Configured endgames should be searched by the secondary engine."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    main_engine = NamedFakeEngine("main", "e2e4")
    endgame_engine = NamedFakeEngine("endgame", "e2e3")
    wrapper.engine = main_engine
    wrapper.endgame_engine = endgame_engine
    wrapper.endgame_engine_max_pieces = 3

    board = chess.Board("4k3/8/8/8/8/8/4K3/8 w - - 0 1")
    result = wrapper.search(board,
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None))

    assert result.move == chess.Move.from_uci("e2e3")
    assert main_engine.calls == 0
    assert endgame_engine.calls == 1


def test_search__keeps_main_engine_above_endgame_threshold() -> None:
    """The secondary engine must not replace the main engine in normal middlegames."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    main_engine = NamedFakeEngine("main", "e2e4")
    endgame_engine = NamedFakeEngine("endgame", "e2e3")
    wrapper.engine = main_engine
    wrapper.endgame_engine = endgame_engine
    wrapper.endgame_engine_max_pieces = 3

    result = wrapper.search(chess.Board(),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None))

    assert result.move == chess.Move.from_uci("e2e4")
    assert main_engine.calls == 1
    assert endgame_engine.calls == 0


def test_search__disables_ponder_for_fast_exact_movetime() -> None:
    """Exact movetime caps must start a fresh search instead of accepting a stale ponderhit."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    engine = PonderRecordingFakeEngine()
    wrapper.engine = engine
    board = chess.Board()
    game = bullet_game(clock_ms=20_000)

    wrapper.search(board,
                   chess.engine.Limit(time=2.0, clock_id="bullet exact movetime"),
                   ponder=True,
                   draw_offered=False,
                   root_moves=chess.engine.PlayResult(None, None),
                   game=game,
                   engine_cfg=disabled_external_move_cfg())

    assert engine.ponder_calls == [False]


def test_search__keeps_ponder_for_fast_hard_movetime_watchdog() -> None:
    """A watchdog movetime with live clock data can still use ponder safely."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    engine = PonderRecordingFakeEngine()
    wrapper.engine = engine
    board = chess.Board()
    game = bullet_game(clock_ms=120_000)

    wrapper.search(board,
                   chess.engine.Limit(white_clock=120.0,
                                      black_clock=12.0,
                                      white_inc=1.0,
                                      black_inc=1.0,
                                      time=12.0,
                                      clock_id="bullet hard watchdog"),
                   ponder=True,
                   draw_offered=False,
                   root_moves=chess.engine.PlayResult(None, None),
                   game=game,
                   engine_cfg=disabled_external_move_cfg())

    assert engine.ponder_calls == [True]


def test_search__records_forcing_mate_for_fast_win_time_management() -> None:
    """A positive mate score should make the next fast-game move eligible for the quick win cap."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    wrapper.engine = MateFakeEngine()

    wrapper.search(chess.Board(),
                   chess.engine.Limit(time=1.0),
                   ponder=False,
                   draw_offered=False,
                   root_moves=chess.engine.PlayResult(None, None))

    assert wrapper.last_search_was_forcing_mate


def test_record_search_result__does_not_treat_missing_score_as_forcing_mate() -> None:
    """Missing score data should not enable fast-win timing."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    result = chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, {})

    wrapper.record_search_result(result, chess.Board())

    assert not wrapper.last_search_was_forcing_mate


def test_search__records_winning_score_for_fast_win_time_management() -> None:
    """A large positive score should make the next fast-game move eligible for the quick win cap."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    wrapper.engine = WinningScoreFakeEngine()

    wrapper.search(chess.Board(),
                   chess.engine.Limit(time=1.0),
                   ponder=False,
                   draw_offered=False,
                   root_moves=chess.engine.PlayResult(None, None))

    assert wrapper.last_search_score_cp == 900


def test_search__accepts_high_rated_draw_offer_in_stable_equal_endgame() -> None:
    """A high-rated opponent's draw offer should be accepted in a stable equal simplified position."""
    wrapper = EngineWrapper({}, high_rated_draw_cfg())
    wrapper.engine = DrawishFakeEngine()
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=True,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=high_rated_blitz_game(),
                            engine_cfg=Configuration({}))

    assert result.draw_offered


def test_search__does_not_accept_high_rated_draw_rule_without_incoming_offer() -> None:
    """The elite draw rule should not make us offer draws proactively."""
    wrapper = EngineWrapper({}, high_rated_draw_cfg())
    wrapper.engine = DrawishFakeEngine()
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=high_rated_blitz_game(),
                            engine_cfg=Configuration({}))

    assert not result.draw_offered


def test_search__does_not_accept_high_rated_draw_rule_for_lower_rated_opponent() -> None:
    """The elite draw rule should not accept offers from ordinary lower-rated opponents."""
    wrapper = EngineWrapper({}, high_rated_draw_cfg())
    wrapper.engine = DrawishFakeEngine()
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=True,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=high_rated_blitz_game(opponent_rating=2700),
                            engine_cfg=Configuration({}))

    assert not result.draw_offered


def test_search__does_not_accept_high_rated_draw_offer_when_opponent_is_in_clock_pressure() -> None:
    """Do not accept elite draw offers when our clock is safe and the opponent is near flagging."""
    wrapper = EngineWrapper({}, Configuration({
        "offer_draw_enabled": True,
        "offer_draw_moves": 10,
        "offer_draw_score": 0,
        "offer_draw_pieces": 10,
        "high_rated_accept_draw_enabled": True,
        "high_rated_accept_draw_min_rating": 3000,
        "high_rated_accept_draw_moves": 2,
        "high_rated_accept_draw_score": 25,
        "high_rated_accept_draw_pieces": 32,
        "high_rated_accept_draw_clock_pressure_enabled": True,
        "high_rated_accept_draw_clock_pressure_own_clock_ms": 30000,
        "high_rated_accept_draw_clock_pressure_opponent_clock_ms": 15000,
        "resign_enabled": False,
        "resign_moves": 3,
        "resign_score": -1000,
    }))
    wrapper.engine = DrawishFakeEngine()
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]
    game = high_rated_blitz_game()
    game.state["wtime"] = 93_000
    game.state["btime"] = 13_000

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=True,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=game,
                            engine_cfg=Configuration({}))

    assert not result.draw_offered


def test_search__accepts_higher_rated_draw_offer_when_bot_is_in_clock_pressure() -> None:
    """Accept stable draw offers from stronger bots when our bullet clock is critical."""
    wrapper = EngineWrapper({}, Configuration({
        "offer_draw_enabled": True,
        "offer_draw_moves": 10,
        "offer_draw_score": 0,
        "offer_draw_pieces": 10,
        "high_rated_accept_draw_enabled": True,
        "high_rated_accept_draw_min_rating": 3100,
        "high_rated_accept_draw_moves": 2,
        "high_rated_accept_draw_score": 25,
        "high_rated_accept_draw_pieces": 32,
        "high_rated_accept_draw_clock_pressure_enabled": True,
        "high_rated_accept_draw_clock_pressure_own_clock_ms": 30000,
        "high_rated_accept_draw_clock_pressure_opponent_clock_ms": 15000,
        "resign_enabled": False,
        "resign_moves": 3,
        "resign_score": -1000,
    }))
    wrapper.engine = DrawishFakeEngine()
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]
    game = high_rated_blitz_game(opponent_rating=3075)
    game.me.rating = 3029
    game.state["wtime"] = 9_459
    game.state["btime"] = 21_850

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=True,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=game,
                            engine_cfg=Configuration({}))

    assert result.draw_offered


def test_search__does_not_accept_incoming_draw_via_generic_offer_rule() -> None:
    """The proactive draw rule must not accept an incoming offer from a non-elite opponent."""
    wrapper = EngineWrapper({}, generic_draw_offer_cfg())
    wrapper.engine = DrawishFakeEngine()
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=True,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=high_rated_blitz_game(opponent_rating=3031),
                            engine_cfg=Configuration({}))

    assert not result.draw_offered


def test_search__does_not_offer_generic_draw_to_lower_rated_bot() -> None:
    """The proactive draw rule should not give lower-rated bots easy draw exits."""
    wrapper = EngineWrapper({}, generic_draw_offer_cfg())
    wrapper.engine = DrawishFakeEngine()
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=high_rated_blitz_game(opponent_rating=2700),
                            engine_cfg=Configuration({}))

    assert not result.draw_offered


def test_search__can_offer_generic_draw_to_higher_rated_bot() -> None:
    """The proactive draw rule may still settle stable drawn games against stronger bots."""
    wrapper = EngineWrapper({}, generic_draw_offer_cfg())
    wrapper.engine = DrawishFakeEngine()
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=high_rated_blitz_game(opponent_rating=3060),
                            engine_cfg=Configuration({}))

    assert result.draw_offered


def test_search__uses_endgame_engine_for_configured_queenless_positions() -> None:
    """Queenless technical positions can be handed to the secondary engine before low piece count."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    main_engine = NamedFakeEngine("main", "e2e4")
    endgame_engine = NamedFakeEngine("endgame", "e2e3")
    wrapper.engine = main_engine
    wrapper.endgame_engine = endgame_engine
    wrapper.endgame_engine_max_pieces = 7
    wrapper.endgame_engine_queenless_max_pieces = 32

    board = chess.Board("rnb1kbnr/pppp1ppp/8/8/8/8/PPPP1PPP/RNB1KBNR w KQkq - 0 1")
    result = wrapper.search(board,
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None))

    assert result.move == chess.Move.from_uci("e2e3")
    assert main_engine.calls == 0
    assert endgame_engine.calls == 1


def test_search__stops_main_engine_ponder_before_endgame_engine_handoff() -> None:
    """Switching to the secondary engine should not leave the main engine pondering in parallel."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    main_engine = PonderingNamedFakeEngine("main", "e2e4", "e7e5")
    endgame_engine = PonderingNamedFakeEngine("endgame", "e2e3")
    wrapper.engine = main_engine
    wrapper.endgame_engine = endgame_engine
    wrapper.endgame_engine_max_pieces = 3

    wrapper.search(chess.Board(),
                   chess.engine.Limit(white_clock=60.0, black_clock=60.0),
                   ponder=True,
                   draw_offered=False,
                   root_moves=chess.engine.PlayResult(None, None))

    wrapper.search(chess.Board("4k3/8/8/8/8/8/4K3/8 w - - 0 1"),
                   chess.engine.Limit(time=1.0),
                   ponder=False,
                   draw_offered=False,
                   root_moves=chess.engine.PlayResult(None, None))

    assert main_engine.pings == 1
    assert endgame_engine.calls == 1


def test_search__filters_repetition_draw_roots_against_lower_rated_bot() -> None:
    """Fast rated games against lower-rated bots should avoid moves that allow an immediate repetition claim."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    engine = RootMovesRecordingFakeEngine()
    wrapper.engine = engine
    wrapper.last_search_score_cp = 20
    board = repetition_draw_board()

    wrapper.search(board,
                   chess.engine.Limit(time=1.0),
                   ponder=False,
                   draw_offered=False,
                   root_moves=chess.engine.PlayResult(None, None),
                   game=bullet_game(),
                   engine_cfg=Configuration({"repetition_guard_use_previous_score": True}))

    root_moves = engine.root_move_calls[-1]
    assert root_moves is not None
    assert chess.Move.from_uci("d2e1") not in root_moves
    assert chess.Move.from_uci("e2f4") in root_moves


def test_search__allows_repetition_draw_roots_against_higher_rated_bot() -> None:
    """Draws remain acceptable against higher-rated bots."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    engine = RootMovesRecordingFakeEngine()
    wrapper.engine = engine
    wrapper.last_search_score_cp = 20
    game = bullet_game()
    game.opponent.rating = 3100
    board = repetition_draw_board()

    wrapper.search(board,
                   chess.engine.Limit(time=1.0),
                   ponder=False,
                   draw_offered=False,
                   root_moves=chess.engine.PlayResult(None, None),
                   game=game,
                   engine_cfg=Configuration({"repetition_guard_use_previous_score": True}))

    assert engine.root_move_calls[-1] is None


def test_search__allows_repetition_draw_roots_when_score_is_losing() -> None:
    """A repetition draw should not be rejected when the previous score says the bot is losing."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    engine = RootMovesRecordingFakeEngine()
    wrapper.engine = engine
    wrapper.last_search_score_cp = -200
    board = repetition_draw_board()

    wrapper.search(board,
                   chess.engine.Limit(time=1.0),
                   ponder=False,
                   draw_offered=False,
                   root_moves=chess.engine.PlayResult(None, None),
                   game=bullet_game(),
                   engine_cfg=Configuration({"repetition_guard_use_previous_score": True}))

    assert engine.root_move_calls[-1] is None


def test_search__keeps_main_engine_for_queenless_positions_above_configured_limit() -> None:
    """Queenless handoff should still respect its configured piece ceiling."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    main_engine = NamedFakeEngine("main", "e2e4")
    endgame_engine = NamedFakeEngine("endgame", "e2e3")
    wrapper.engine = main_engine
    wrapper.endgame_engine = endgame_engine
    wrapper.endgame_engine_max_pieces = 7
    wrapper.endgame_engine_queenless_max_pieces = 20

    result = wrapper.search(chess.Board("rnb1kbnr/pppp1ppp/8/8/8/8/PPPP1PPP/RNB1KBNR w KQkq - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None))

    assert result.move == chess.Move.from_uci("e2e4")
    assert main_engine.calls == 1
    assert endgame_engine.calls == 0


def test_search__extends_shallow_bullet_result_once() -> None:
    """A shallow result with safe clock should get one short follow-up search."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    fake_engine = FakeEngine()
    wrapper.engine = fake_engine
    engine_cfg = Configuration({
        "shallow_search_guard": {
            "enabled": True,
            "speeds": ["bullet"],
            "min_depth": 10,
            "extra_movetime_ms": 700,
            "min_clock_ms": 15000,
            "min_ply": 0,
        },
    })

    result = wrapper.search(chess.Board(),
                            chess.engine.Limit(white_clock=24, black_clock=24),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=bullet_game(),
                            engine_cfg=engine_cfg)

    assert result.move == chess.Move.from_uci("d2d4")
    assert len(fake_engine.calls) == 2
    assert fake_engine.calls[1].time == 0.7
    assert len(wrapper.scores) == 1
    assert wrapper.scores[0].relative.score() == 25


def test_search__keeps_original_result_when_shallow_extension_is_worse() -> None:
    """A follow-up shallow search should not replace a deeper original result."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    fake_engine = WorseFollowUpFakeEngine()
    wrapper.engine = fake_engine
    engine_cfg = Configuration({
        "shallow_search_guard": {
            "enabled": True,
            "speeds": ["blitz"],
            "min_depth": 12,
            "extra_movetime_ms": 1200,
            "min_clock_ms": 30000,
            "min_ply": 0,
        },
    })

    result = wrapper.search(chess.Board(),
                            chess.engine.Limit(white_clock=180, black_clock=180),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=fast_game("blitz", 180000, 180000),
                            engine_cfg=engine_cfg)

    assert result.move == chess.Move.from_uci("e2e4")
    assert result.info["depth"] == 8
    assert len(fake_engine.calls) == 2


def test_search__extends_depth_eleven_result_against_higher_rated_bot() -> None:
    """A depth-11 bullet result against a stronger bot should get a tactical follow-up search."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    fake_engine = DepthElevenThenThirteenFakeEngine()
    wrapper.engine = fake_engine
    game = fast_game("bullet", 60000, 38000)
    game.me.rating = 3034
    game.opponent.rating = 3139
    game.opponent.title = "BOT"
    game.opponent.is_bot = True
    game.state["wtime"] = 38000
    game.state["btime"] = 28000
    engine_cfg = Configuration({
        "shallow_search_guard": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "min_depth": 6,
            "high_rated_bot_min_depth": 12,
            "high_rated_bot_min_rating": 3000,
            "extra_movetime_ms": 1500,
            "min_clock_ms": 30000,
            "min_ply": 10,
        },
    })

    result = wrapper.search(mzn_bgmqz_depth_eleven_miss_board(),
                            chess.engine.Limit(white_clock=38, black_clock=28),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=game,
                            engine_cfg=engine_cfg)

    assert result.move == chess.Move.from_uci("f4d2")
    assert result.info["depth"] == 13
    assert len(fake_engine.calls) == 2
    assert fake_engine.calls[1].time == 1.5


def test_apply_bullet_time_management__keeps_high_clock_blitz_uncapped() -> None:
    """Blitz with plenty of time should let Stockfish use normal clock management."""
    game = fast_game("blitz", 240000, 240000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "max_clock_ms": 12000,
            "high_clock_threshold_ms": 60000,
            "high_clock_ms": 8000,
            "low_clock_threshold_ms": 20000,
            "low_clock_ms": 3500,
            "critical_clock_threshold_ms": 8000,
            "critical_clock_ms": 900,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 180,
        },
    })

    limit = chess.engine.Limit(white_clock=240.0, black_clock=240.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg)

    assert capped.white_clock == 240.0
    assert capped.black_clock == 240.0


def test_apply_bullet_time_management__caps_low_clock_blitz_when_enabled() -> None:
    """Blitz caps should still protect the bot once its own clock is low."""
    game = fast_game("blitz", 240000, 59000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "max_clock_ms": 12000,
            "high_clock_threshold_ms": 60000,
            "high_clock_ms": 8000,
            "low_clock_threshold_ms": 20000,
            "low_clock_ms": 3500,
            "critical_clock_threshold_ms": 8000,
            "critical_clock_ms": 900,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 180,
        },
    })

    limit = chess.engine.Limit(white_clock=59.0, black_clock=240.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg)

    assert capped.white_clock == 8.0
    assert capped.black_clock == 240.0


def test_apply_bullet_time_management__can_force_movetime_caps() -> None:
    """Engines with loose clock management can receive an exact movetime cap."""
    game = fast_game("blitz", 240000, 59000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "force_movetime_caps": True,
            "max_clock_ms": 12000,
            "high_clock_threshold_ms": 60000,
            "high_clock_ms": 8000,
            "low_clock_threshold_ms": 20000,
            "low_clock_ms": 3500,
            "critical_clock_threshold_ms": 8000,
            "critical_clock_ms": 900,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 180,
        },
    })

    limit = chess.engine.Limit(white_clock=59.0, black_clock=240.0, white_inc=0.0, black_inc=0.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg)

    assert capped.time == 8.0
    assert capped.white_clock is None
    assert capped.black_clock is None
    assert capped.white_inc is None
    assert capped.black_inc is None


def test_apply_bullet_time_management__can_force_movetime_caps_on_high_clock() -> None:
    """A large threshold lets Lc0-style configs cap every fast-game move."""
    game = fast_game("blitz", 300000, 260000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "force_movetime_caps": True,
            "max_clock_ms": 8000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 5000,
            "low_clock_threshold_ms": 20000,
            "low_clock_ms": 2200,
            "critical_clock_threshold_ms": 8000,
            "critical_clock_ms": 700,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 100,
        },
    })

    limit = chess.engine.Limit(white_clock=260.0, black_clock=260.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg)

    assert capped.time == 5.0
    assert capped.white_clock is None
    assert capped.black_clock is None


def test_apply_bullet_time_management__can_limit_high_clock_without_forcing_movetime() -> None:
    """High-clock Lc0 configs can cap the reported clock while preserving engine time management."""
    game = fast_game("blitz", 300000, 220000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "force_movetime_caps": True,
            "force_movetime_threshold_ms": 30000,
            "max_clock_ms": 30000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 30000,
            "low_clock_threshold_ms": 30000,
            "low_clock_ms": 5000,
            "critical_clock_threshold_ms": 5000,
            "critical_clock_ms": 1000,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 500,
        },
    })

    limit = chess.engine.Limit(white_clock=220.0, black_clock=220.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg)

    assert capped.time is None
    assert capped.white_clock == 30.0
    assert capped.black_clock == 220.0


def test_apply_bullet_time_management__adds_hard_cap_while_preserving_clock_management() -> None:
    """Lc0 can receive clock data and a movetime watchdog in the same fast-game search."""
    game = fast_game("blitz", 300000, 220000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "force_movetime_caps": True,
            "force_movetime_threshold_ms": 30000,
            "hard_movetime_caps": True,
            "max_clock_ms": 30000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 30000,
            "low_clock_threshold_ms": 30000,
            "low_clock_ms": 5000,
            "critical_clock_threshold_ms": 5000,
            "critical_clock_ms": 1000,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 500,
        },
    })

    limit = chess.engine.Limit(white_clock=220.0, black_clock=220.0, white_inc=2.0, black_inc=2.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg)

    assert capped.time == 30.0
    assert capped.white_clock == 30.0
    assert capped.black_clock == 220.0
    assert capped.white_inc == 2.0
    assert capped.black_inc == 2.0


def test_apply_bullet_time_management__uses_exact_movetime_when_opponent_is_low_on_clock() -> None:
    """When the opponent is nearly flagged and our clock is rich, spend enough time to avoid cheap tactical losses."""
    game = fast_game("bullet", 120000, 80000)
    game.state["btime"] = 5000
    game.state["winc"] = 1000
    game.state["binc"] = 1000
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet"],
            "force_movetime_caps": True,
            "force_movetime_threshold_ms": 30000,
            "hard_movetime_caps": True,
            "max_clock_ms": 12000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 12000,
            "low_clock_threshold_ms": 30000,
            "low_clock_ms": 5000,
            "critical_clock_threshold_ms": 5000,
            "critical_clock_ms": 1000,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 500,
            "clock_pressure_own_clock_threshold_ms": 30000,
            "clock_pressure_opponent_clock_threshold_ms": 10000,
            "clock_pressure_min_ply": 20,
            "clock_pressure_movetime_ms": 6000,
        },
    })
    board = chess.Board()
    for move in ["g1f3", "g8f6", "g2g3", "g7g6", "f1g2", "f8g7", "e1g1", "e8g8", "d2d3", "d7d6",
                 "e2e4", "e7e5", "b1c3", "b8c6", "h2h3", "h7h6", "c1e3", "c8e6", "d1d2", "d8d7"]:
        board.push_uci(move)

    limit = chess.engine.Limit(white_clock=80.0, black_clock=5.0, white_inc=1.0, black_inc=1.0)
    capped = apply_bullet_time_management(board, game, limit, engine_cfg)

    assert capped.time == 6.0
    assert capped.white_clock is None
    assert capped.black_clock is None
    assert capped.white_inc is None
    assert capped.black_inc is None


def test_apply_bullet_time_management__forces_movetime_under_threshold() -> None:
    """Once the bot clock is low, cap the move with exact movetime."""
    game = fast_game("blitz", 300000, 29000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "force_movetime_caps": True,
            "force_movetime_threshold_ms": 30000,
            "max_clock_ms": 30000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 30000,
            "low_clock_threshold_ms": 30000,
            "low_clock_ms": 5000,
            "critical_clock_threshold_ms": 5000,
            "critical_clock_ms": 1000,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 500,
        },
    })

    limit = chess.engine.Limit(white_clock=29.0, black_clock=220.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg)

    assert capped.time == 5.0
    assert capped.white_clock is None
    assert capped.black_clock is None


def test_apply_bullet_time_management__uses_fast_win_cap_after_forcing_mate() -> None:
    """Once a forced mate is known, low-clock blitz should convert quickly instead of using the full low cap."""
    game = fast_game("blitz", 300000, 24000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "force_movetime_caps": True,
            "force_movetime_threshold_ms": 30000,
            "max_clock_ms": 30000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 30000,
            "low_clock_threshold_ms": 30000,
            "low_clock_ms": 5000,
            "critical_clock_threshold_ms": 5000,
            "critical_clock_ms": 1000,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 500,
            "winning_mate_clock_threshold_ms": 30000,
            "winning_mate_clock_ms": 1000,
        },
    })

    limit = chess.engine.Limit(white_clock=24.0, black_clock=220.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg, fast_win=True)

    assert capped.time == 1.0
    assert capped.white_clock is None
    assert capped.black_clock is None


def test_apply_bullet_time_management__uses_fast_win_cap_after_large_winning_score() -> None:
    """A large previous score should reduce low-clock conversion time without requiring mate."""
    game = fast_game("blitz", 300000, 24000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "force_movetime_caps": True,
            "force_movetime_threshold_ms": 30000,
            "max_clock_ms": 30000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 30000,
            "low_clock_threshold_ms": 30000,
            "low_clock_ms": 5000,
            "critical_clock_threshold_ms": 5000,
            "critical_clock_ms": 1000,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 500,
            "winning_score_threshold_cp": 800,
            "winning_score_clock_threshold_ms": 30000,
            "winning_score_clock_ms": 1500,
        },
    })

    limit = chess.engine.Limit(white_clock=24.0, black_clock=220.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg, last_score_cp=900)

    assert capped.time == 1.5
    assert capped.white_clock is None
    assert capped.black_clock is None


def test_apply_bullet_time_management__caps_equal_simplified_blitz_positions() -> None:
    """Stable equal simplified blitz positions should not burn the full high-clock watchdog."""
    game = fast_game("blitz", 300000, 270000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "force_movetime_caps": True,
            "force_movetime_threshold_ms": 30000,
            "hard_movetime_caps": True,
            "max_clock_ms": 30000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 30000,
            "low_clock_threshold_ms": 30000,
            "low_clock_ms": 5000,
            "critical_clock_threshold_ms": 5000,
            "critical_clock_ms": 1000,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 500,
            "equal_simplified_score_threshold_cp": 25,
            "equal_simplified_piece_threshold": 12,
            "equal_simplified_clock_threshold_ms": 600000,
            "equal_simplified_clock_ms": 4000,
        },
    })
    board = chess.Board("8/8/8/4k3/8/4K3/8/8 w - - 0 1")

    limit = chess.engine.Limit(white_clock=270.0, black_clock=270.0, white_inc=2.0, black_inc=2.0)
    capped = apply_bullet_time_management(board, game, limit, engine_cfg, last_score_cp=10)

    assert capped.time == 4.0
    assert capped.white_clock == 4.0
    assert capped.black_clock == 270.0


def test_apply_bullet_time_management__keeps_complex_equal_blitz_positions_uncapped_by_equal_rule() -> None:
    """The equal-position cap should not shorten complex middlegames just because the score is near 0."""
    game = fast_game("blitz", 300000, 270000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "force_movetime_caps": True,
            "force_movetime_threshold_ms": 30000,
            "hard_movetime_caps": True,
            "max_clock_ms": 30000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 30000,
            "low_clock_threshold_ms": 30000,
            "low_clock_ms": 5000,
            "critical_clock_threshold_ms": 5000,
            "critical_clock_ms": 1000,
            "emergency_clock_threshold_ms": 2500,
            "emergency_clock_ms": 500,
            "equal_simplified_score_threshold_cp": 25,
            "equal_simplified_piece_threshold": 12,
            "equal_simplified_clock_threshold_ms": 600000,
            "equal_simplified_clock_ms": 4000,
        },
    })

    limit = chess.engine.Limit(white_clock=270.0, black_clock=270.0, white_inc=2.0, black_inc=2.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg, last_score_cp=10)

    assert capped.time == 30.0
    assert capped.white_clock == 30.0
    assert capped.black_clock == 270.0


def test_apply_bullet_time_management__prefers_blitz_time_management_for_blitz() -> None:
    """If blitz_time_management is defined and enabled, it should be preferred over bullet_time_management for blitz."""
    game = fast_game("blitz", 300000, 270000)
    engine_cfg = Configuration({
        "bullet_time_management": {
            "enabled": True,
            "speeds": ["bullet"],
            "max_clock_ms": 10000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 10000,
            "low_clock_threshold_ms": 0,
            "low_clock_ms": 0,
            "critical_clock_threshold_ms": 0,
            "critical_clock_ms": 0,
            "emergency_clock_threshold_ms": 0,
            "emergency_clock_ms": 0,
        },
        "blitz_time_management": {
            "enabled": True,
            "max_clock_ms": 120000,
            "high_clock_threshold_ms": 600000,
            "high_clock_ms": 120000,
            "low_clock_threshold_ms": 0,
            "low_clock_ms": 0,
            "critical_clock_threshold_ms": 0,
            "critical_clock_ms": 0,
            "emergency_clock_threshold_ms": 0,
            "emergency_clock_ms": 0,
        }
    })

    limit = chess.engine.Limit(white_clock=270.0, black_clock=270.0)
    capped = apply_bullet_time_management(chess.Board(), game, limit, engine_cfg)

    assert capped.white_clock == 120.0


class RepetitionFakeEngine:
    """Engine protocol that exposes root move filtering behavior."""

    def __init__(self, repeated_move: str) -> None:
        """Create a fake engine that falls back to repeated_move when no root moves are supplied."""
        self.id = {"name": "RepetitionFakeEngine"}
        self.repeated_move = chess.Move.from_uci(repeated_move)
        self.root_moves: list[chess.Move] | None = None

    def play(self,
             board: chess.Board,
             _limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        """Record root moves and return the first available move."""
        del info, ponder, draw_offered
        self.root_moves = root_moves
        move = root_moves[0] if root_moves else self.repeated_move
        return chess.engine.PlayResult(move, None, {
            "depth": 12,
            "score": chess.engine.PovScore(chess.engine.Cp(0), board.turn),
        })


class IgnoringRootMovesRepetitionFakeEngine(RepetitionFakeEngine):
    """Engine protocol that records root moves but returns the repeated move anyway."""

    def play(self,
             board: chess.Board,
             _limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        """Record root moves and return the repeated move."""
        del board, info, ponder, draw_offered
        self.root_moves = root_moves
        return chess.engine.PlayResult(self.repeated_move, None, {
            "depth": 12,
            "score": chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE),
        })


class LosingAlternativeRepetitionFakeEngine(RepetitionFakeEngine):
    """Engine protocol where avoiding an immediate repetition is much worse."""

    def play(self,
             board: chess.Board,
             _limit: chess.engine.Limit,
             info: chess.engine.Info = chess.engine.INFO_NONE,
             ponder: bool = False,
             draw_offered: bool = False,
             root_moves: list[chess.Move] | None = None) -> chess.engine.PlayResult:
        """Return a drawish repeated move unless root moves force a bad alternative."""
        del board, info, ponder, draw_offered
        self.root_moves = root_moves
        if root_moves and self.repeated_move not in root_moves:
            return chess.engine.PlayResult(root_moves[0], None, {
                "depth": 20,
                "score": chess.engine.PovScore(chess.engine.Cp(-600), chess.WHITE),
            })

        return chess.engine.PlayResult(self.repeated_move, None, {
            "depth": 20,
            "score": chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE),
        })


class FakeDrawLichess:
    """Capture draw answers and move submissions."""

    def __init__(self) -> None:
        self.accepted_draws: list[tuple[str, bool]] = []
        self.moves: list[tuple[str, chess.engine.PlayResult]] = []

    def accept_draw(self, game_id: str, accept: bool) -> bool:
        self.accepted_draws.append((game_id, accept))
        return accept

    def make_move(self, game_id: str, move: chess.engine.PlayResult) -> None:
        self.moves.append((game_id, move))


def lower_rated_draw_guard_cfg() -> Configuration:
    """Create draw config that refuses normal draw offers when we substantially outrate the opponent."""
    return Configuration({
        "offer_draw_enabled": True,
        "offer_draw_moves": 2,
        "offer_draw_score": 25,
        "offer_draw_pieces": 32,
        "offer_draw_rating_gap_limit": 40,
        "high_rated_accept_draw_enabled": False,
        "resign_enabled": False,
        "resign_moves": 3,
        "resign_score": -1000,
    })


def target_floor_draw_cfg() -> Configuration:
    """Create draw config that only proactively offers normal draws inside the target rating band."""
    return Configuration({
        "offer_draw_enabled": True,
        "offer_draw_moves": 2,
        "offer_draw_score": 25,
        "offer_draw_pieces": 32,
        "offer_draw_rating_gap_limit": 0,
        "offer_draw_min_rating": 3080,
        "high_rated_accept_draw_enabled": False,
        "resign_enabled": False,
        "resign_moves": 3,
        "resign_score": -1000,
    })


def clock_guard_draw_cfg() -> Configuration:
    """Create draw config that keeps playing when the opponent is close to flagging."""
    return Configuration({
        "offer_draw_enabled": True,
        "offer_draw_moves": 2,
        "offer_draw_score": 25,
        "offer_draw_pieces": 32,
        "offer_draw_rating_gap_limit": 0,
        "offer_draw_min_rating": 3080,
        "offer_draw_clock_advantage_enabled": True,
        "offer_draw_clock_advantage_speeds": ["bullet", "blitz"],
        "offer_draw_clock_advantage_opponent_ms": 15000,
        "offer_draw_clock_advantage_min_ms": 60000,
        "high_rated_accept_draw_enabled": False,
        "resign_enabled": False,
        "resign_moves": 3,
        "resign_score": -1000,
    })


def test_submit_move_or_accept_draw__accepts_incoming_draw_without_moving() -> None:
    """Incoming accepted draw offers require the Lichess draw endpoint, not a move with offeringDraw."""
    game = high_rated_blitz_game(opponent_rating=3096)
    game.state["bdraw"] = True
    li = FakeDrawLichess()
    move = chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, draw_offered=True)

    submit_move_or_accept_draw(li, game, move)

    assert li.accepted_draws == [(game.id, True)]
    assert li.moves == []


def test_submit_move_or_accept_draw__keeps_proactive_draw_offer_on_move() -> None:
    """Without an incoming draw offer, draw_offered still means offer a draw with the move."""
    game = high_rated_blitz_game(opponent_rating=3096)
    li = FakeDrawLichess()
    move = chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, draw_offered=True)

    submit_move_or_accept_draw(li, game, move)

    assert li.accepted_draws == []
    assert li.moves == [(game.id, move)]


def test_submit_move_or_accept_draw__uses_captured_incoming_draw_offer() -> None:
    """A captured incoming draw offer should survive later game-state mutation before submission."""
    game = high_rated_blitz_game(opponent_rating=3096)
    li = FakeDrawLichess()
    move = chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None, draw_offered=True)

    submit_move_or_accept_draw(li, game, move, incoming_draw_offered=True)

    assert li.accepted_draws == [(game.id, True)]
    assert li.moves == []


def test_search__does_not_accept_normal_draw_offer_when_lower_rated_gap_exceeds_limit() -> None:
    """The normal draw rule should keep playing against lower-rated opponents when configured."""
    wrapper = EngineWrapper({}, lower_rated_draw_guard_cfg())
    wrapper.engine = DrawishFakeEngine()
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=True,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=high_rated_blitz_game(opponent_rating=2950),
                            engine_cfg=Configuration({}))

    assert not result.draw_offered


def test_search__does_not_offer_normal_draw_below_target_rating_floor() -> None:
    """The normal draw rule should not voluntarily lock in draws below the target opponent band."""
    wrapper = EngineWrapper({}, target_floor_draw_cfg())
    wrapper.engine = cast(FillerEngine, DrawishFakeEngine())
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=high_rated_blitz_game(opponent_rating=3060),
                            engine_cfg=Configuration({}))

    assert not result.draw_offered


def test_search__offers_normal_draw_at_target_rating_floor() -> None:
    """The target floor should still allow normal draw offers against target-band opponents."""
    wrapper = EngineWrapper({}, target_floor_draw_cfg())
    wrapper.engine = cast(FillerEngine, DrawishFakeEngine())
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=high_rated_blitz_game(opponent_rating=3080),
                            engine_cfg=Configuration({}))

    assert result.draw_offered


def test_search__does_not_accept_normal_draw_when_opponent_is_near_flagging() -> None:
    """A large bullet clock edge should keep the bot playing instead of accepting a normal draw offer."""
    wrapper = EngineWrapper({}, clock_guard_draw_cfg())
    wrapper.engine = cast(FillerEngine, DrawishFakeEngine())
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]
    game = high_rated_blitz_game(opponent_rating=3097)
    game.speed = "bullet"
    game.state["wtime"] = 97378
    game.state["btime"] = 11080

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=True,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=game,
                            engine_cfg=Configuration({}))

    assert not result.draw_offered


def test_search__accepts_zero_score_draw_offer_despite_clock_edge_when_configured() -> None:
    """Exact 0.00 positions should not be forced past a high-rated draw offer solely on clock."""
    cfg = clock_guard_draw_cfg()
    cfg.config["normal_draw_accept_enabled"] = True
    cfg.config["offer_draw_clock_advantage_accept_min_score_cp"] = 1
    wrapper = EngineWrapper({}, cfg)
    wrapper.engine = cast(FillerEngine, NamedFakeEngine("main", "e2e3"))
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE)]
    game = high_rated_blitz_game(opponent_rating=3096)
    game.speed = "bullet"
    game.state["wtime"] = 65300
    game.state["btime"] = 33320

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=True,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=game,
                            engine_cfg=Configuration({"repetition_guard_use_previous_score": True}))

    assert result.draw_offered


def test_search__does_not_offer_normal_draw_when_opponent_is_near_flagging() -> None:
    """A large bullet clock edge should keep the bot from offering a normal draw."""
    wrapper = EngineWrapper({}, clock_guard_draw_cfg())
    wrapper.engine = cast(FillerEngine, DrawishFakeEngine())
    wrapper.scores = [chess.engine.PovScore(chess.engine.Cp(5), chess.WHITE)]
    game = high_rated_blitz_game(opponent_rating=3115)
    game.speed = "bullet"
    game.state["wtime"] = 92000
    game.state["btime"] = 10700

    result = wrapper.search(chess.Board("8/8/8/8/8/8/4K3/4k3 w - - 0 1"),
                            chess.engine.Limit(time=1.0),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=game,
                            engine_cfg=Configuration({}))

    assert not result.draw_offered


def test_search__filters_immediate_threefold_repetition_when_enabled() -> None:
    """Against lower-rated bots, do not let the engine choose an immediate threefold repetition."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    fake_engine = RepetitionFakeEngine("d7g4")
    wrapper.engine = fake_engine
    board = chess.Board()
    for move in ["e2e4", "e7e5", "g1f3", "b8c6", "d2d4", "e5d4", "f3d4", "f8c5",
                 "c1e3", "d8f6", "c2c3", "g8e7", "f1c4", "c6e5", "c4e2", "f6g6",
                 "e1g1", "d7d6", "f1e1", "c8h3", "e2f1", "h3g4", "f1e2", "g4h3",
                 "e2f1", "h3g4", "d1a4", "g4d7", "a4d1"]:
        board.push(chess.Move.from_uci(move))
    repeated_move = chess.Move.from_uci("d7g4")
    repeated_board = board.copy(stack=True)
    repeated_board.push(repeated_move)
    assert repeated_board.is_repetition(3)
    engine_cfg = Configuration({
        "repetition_guard": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
        },
    })

    result = wrapper.search(board,
                            chess.engine.Limit(white_clock=60, black_clock=60),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=bullet_game(),
                            engine_cfg=engine_cfg)

    assert fake_engine.root_moves
    assert repeated_move not in fake_engine.root_moves
    assert result.move != repeated_move


def test_search__filters_repetition_against_higher_rated_opponent_with_large_clock_edge() -> None:
    """A large clock edge should allow repetition avoidance even when the opponent outrates the bot."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    fake_engine = RepetitionFakeEngine("d7g4")
    wrapper.engine = fake_engine
    board = chess.Board()
    for move in ["e2e4", "e7e5", "g1f3", "b8c6", "d2d4", "e5d4", "f3d4", "f8c5",
                 "c1e3", "d8f6", "c2c3", "g8e7", "f1c4", "c6e5", "c4e2", "f6g6",
                 "e1g1", "d7d6", "f1e1", "c8h3", "e2f1", "h3g4", "f1e2", "g4h3",
                 "e2f1", "h3g4", "d1a4", "g4d7", "a4d1"]:
        board.push(chess.Move.from_uci(move))
    repeated_move = chess.Move.from_uci("d7g4")
    repeated_board = board.copy(stack=True)
    repeated_board.push(repeated_move)
    assert repeated_board.is_repetition(3)
    game = bullet_game()
    game.black.rating = 3065
    game.state["wtime"] = 101679
    game.state["btime"] = 31320
    engine_cfg = Configuration({
        "repetition_guard": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "min_rating_gap": -25,
            "clock_advantage_override_enabled": True,
            "clock_advantage_override_speeds": ["bullet", "blitz"],
            "clock_advantage_override_opponent_ms": 40000,
            "clock_advantage_override_min_ms": 60000,
        },
    })

    result = wrapper.search(board,
                            chess.engine.Limit(white_clock=101, black_clock=31),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=game,
                            engine_cfg=engine_cfg)

    assert fake_engine.root_moves
    assert repeated_move not in fake_engine.root_moves
    assert result.move != repeated_move


def test_search__avoids_move_allowing_opponent_immediate_threefold_with_clock_edge() -> None:
    """Do not hand the opponent a one-move threefold claim when the bot has a bullet clock edge."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    fake_engine = RepetitionFakeEngine("d3b4")
    wrapper.engine = fake_engine
    board = chess.Board()
    for san in [
            "d4", "Nf6", "c4", "e6", "Nf3", "d5", "Nc3", "Bb4",
            "Qa4+", "Nc6", "e3", "O-O", "Qc2", "Ne7", "Bd2", "c5",
            "a3", "Bxc3", "Bxc3", "cxd4", "Bxd4", "Bd7", "Be2", "Rc8",
            "O-O", "dxc4", "Rfd1", "Ng6", "a4", "Qc7", "Nd2", "e5",
            "Bc3", "Nd5", "Nxc4", "Nxc3", "Qxc3", "Be6", "Nd6", "Qxc3",
            "bxc3", "Rxc3", "Nxb7", "Rb8", "Nd6", "Ne7", "a5", "g6",
            "Nb5", "Rc2", "Bf1", "a6", "Nd6", "Rc6", "Rac1", "f5",
            "f3", "Kf8", "e4", "h5", "h4", "f4", "Kh1", "Rb4",
            "Kg1", "Rb8", "Kh2", "Rb4", "Be2", "Rb8", "Kh1", "Bg8",
            "Bf1", "Be6", "Kg1", "Rb4", "Kh2", "Rb8", "Be2", "Rb4",
            "Bf1", "Rb8", "Rxc6", "Nxc6", "Bc4", "Ke7", "Bxe6", "Kxe6",
            "Nc4", "Rd8", "Rxd8", "Nxd8", "Nb2", "Kd6", "Nd3", "Nc6",
            "Kg1", "Nxa5", "Nb4", "Nc4", "Nxa6", "Ne3", "Nb4", "Kc5",
            "Nd3+", "Kd4", "Nb4", "Kc5", "Nd3+", "Kd4",
    ]:
        board.push_san(san)
    repeated_move = chess.Move.from_uci("d3b4")
    repeated_board = board.copy(stack=True)
    repeated_board.push(repeated_move)
    claim_board = repeated_board.copy(stack=True)
    claim_board.push(chess.Move.from_uci("d4c5"))
    assert not repeated_board.is_repetition(3)
    assert claim_board.is_repetition(3)
    game = bullet_game()
    game.black.rating = 3105
    game.state["wtime"] = 64270
    game.state["btime"] = 25470
    engine_cfg = Configuration({
        "repetition_guard": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "min_rating_gap": -25,
            "avoid_opponent_immediate_claim": True,
            "clock_advantage_override_enabled": True,
            "clock_advantage_override_speeds": ["bullet", "blitz"],
            "clock_advantage_override_opponent_ms": 40000,
            "clock_advantage_override_min_ms": 30000,
        },
    })

    result = wrapper.search(board,
                            chess.engine.Limit(white_clock=64, black_clock=25),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=game,
                            engine_cfg=engine_cfg)

    assert fake_engine.root_moves
    assert repeated_move not in fake_engine.root_moves
    assert result.move != repeated_move


def test_search__does_not_play_filtered_repetition_if_engine_returns_it() -> None:
    """Do not trust an engine result that violates repetition-guard root moves."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    fake_engine = IgnoringRootMovesRepetitionFakeEngine("d7g4")
    wrapper.engine = cast(FillerEngine, fake_engine)
    board = chess.Board()
    for move in ["e2e4", "e7e5", "g1f3", "b8c6", "d2d4", "e5d4", "f3d4", "f8c5",
                 "c1e3", "d8f6", "c2c3", "g8e7", "f1c4", "c6e5", "c4e2", "f6g6",
                 "e1g1", "d7d6", "f1e1", "c8h3", "e2f1", "h3g4", "f1e2", "g4h3",
                 "e2f1", "h3g4", "d1a4", "g4d7", "a4d1"]:
        board.push(chess.Move.from_uci(move))
    repeated_move = chess.Move.from_uci("d7g4")
    repeated_board = board.copy(stack=True)
    repeated_board.push(repeated_move)
    assert repeated_board.is_repetition(3)
    engine_cfg = Configuration({
        "repetition_guard": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
        },
    })

    result = wrapper.search(board,
                            chess.engine.Limit(white_clock=60, black_clock=60),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=bullet_game(),
                            engine_cfg=engine_cfg)

    assert fake_engine.root_moves
    assert repeated_move not in fake_engine.root_moves
    assert result.move in fake_engine.root_moves
    assert result.move != repeated_move


def test_search__keeps_repetition_when_safe_alternative_loses_too_much() -> None:
    """Avoiding a repetition should not force a clearly losing move."""
    wrapper = EngineWrapper({}, draw_or_resign_cfg())
    fake_engine = LosingAlternativeRepetitionFakeEngine("d7g4")
    wrapper.engine = cast(FillerEngine, fake_engine)
    board = chess.Board()
    for move in ["e2e4", "e7e5", "g1f3", "b8c6", "d2d4", "e5d4", "f3d4", "f8c5",
                 "c1e3", "d8f6", "c2c3", "g8e7", "f1c4", "c6e5", "c4e2", "f6g6",
                 "e1g1", "d7d6", "f1e1", "c8h3", "e2f1", "h3g4", "f1e2", "g4h3",
                 "e2f1", "h3g4", "d1a4", "g4d7", "a4d1"]:
        board.push(chess.Move.from_uci(move))
    repeated_move = chess.Move.from_uci("d7g4")
    repeated_board = board.copy(stack=True)
    repeated_board.push(repeated_move)
    assert repeated_board.is_repetition(3)
    engine_cfg = Configuration({
        "repetition_guard": {
            "enabled": True,
            "speeds": ["bullet", "blitz"],
            "max_score_loss_cp": 150,
        },
    })

    result = wrapper.search(board,
                            chess.engine.Limit(white_clock=60, black_clock=60),
                            ponder=False,
                            draw_offered=False,
                            root_moves=chess.engine.PlayResult(None, None),
                            game=bullet_game(),
                            engine_cfg=engine_cfg)

    assert result.move == repeated_move
