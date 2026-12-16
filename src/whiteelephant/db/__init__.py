"""SQLite data layer. Table models live in ``whiteelephant.models``."""

from whiteelephant.errors import RuleError

from .game import end_game, reset_game, start_final_round
from .gifts import release_gift, save_gift, steal, unwrap
from .players import enroll, remove_player
from .queries import gifts, players, turns
from .schema import init
from .settings import get_setting, lock_enabled, phase, set_setting
from .turns import insert_turn, shuffle_pending, skip_turn

__all__ = [
    "RuleError",
    "end_game",
    "enroll",
    "get_setting",
    "gifts",
    "init",
    "insert_turn",
    "lock_enabled",
    "phase",
    "players",
    "release_gift",
    "remove_player",
    "reset_game",
    "save_gift",
    "set_setting",
    "shuffle_pending",
    "skip_turn",
    "start_final_round",
    "steal",
    "turns",
    "unwrap",
]
