from pydantic import ValidationError
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError

from whiteelephant.errors import RuleError
from whiteelephant.models import Gift, Player, PlayerCreate

from . import settings
from .session import session
from .turns import load_queue


def enroll(name: str, hint: str) -> int:
    """Add a player, their gift tile, and a turn at the end of the order."""
    try:
        new = PlayerCreate(name=name, hint=hint)
    except ValidationError:
        raise RuleError("Name is required.") from None
    with session() as s:
        if not settings.phase(s).is_main:
            raise RuleError("Enrollment is closed once the final round has started.")
        player = Player(name=new.name)
        s.add(player)
        try:
            s.flush()
        except IntegrityError:
            raise RuleError(f"'{new.name}' is already enrolled.") from None
        s.add(Gift(gifter_id=player.id, hint=new.hint))
        s.add(load_queue(s).append(player.id))
    return player.id


def remove_player(player_id: int) -> None:
    """Remove the player, their own gift tile, and their turns."""
    with session() as s:
        s.execute(delete(Gift).where(Gift.gifter_id == player_id))
        s.execute(delete(Player).where(Player.id == player_id))
