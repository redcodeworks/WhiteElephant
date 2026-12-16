"""Game lifecycle: final round, ending, and resetting."""

from sqlalchemy import delete, select, update

from whiteelephant.errors import RuleError
from whiteelephant.models import Gift, Phase, Player, Turn, TurnQueue

from . import settings
from .session import session
from .turns import load_queue


def start_final_round() -> None:
    """Every player gets a turn again, in the reverse of the original order."""
    with session() as s:
        if not settings.phase(s).is_main:
            raise RuleError("The final round has already started.")
        s.add_all(load_queue(s).final_round())
        settings.set_setting("phase", Phase.FINAL, s)


def end_game() -> None:
    """Someone stood pat: the game is over."""
    with session() as s:
        load_queue(s).finish()
        settings.set_setting("phase", Phase.OVER, s)


def reset_game(wipe_players: bool = False) -> None:
    """Back to the start. Keeps players, hints and gifters unless wipe_players is set."""
    with session() as s:
        s.execute(delete(Turn))
        match wipe_players:
            case True:
                s.execute(delete(Gift))
                s.execute(delete(Player))
            case False:
                s.execute(
                    update(Gift).values(
                        description="",
                        owner_id=None,
                        prev_owner_id=None,
                        steals=0,
                        unwrapped=False,
                        final_stolen=False,
                    )
                )
                s.add_all(TurnQueue.fresh(s.scalars(select(Player.id).order_by(Player.id))))
        settings.set_setting("phase", Phase.MAIN, s)
