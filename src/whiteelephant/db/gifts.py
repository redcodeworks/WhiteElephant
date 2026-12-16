"""Gift persistence. The rules live on ``whiteelephant.models.Gift``."""

from sqlalchemy import select
from sqlmodel import Session

from whiteelephant.errors import RuleError
from whiteelephant.models import Gift, GiftEdit, TurnKind

from . import settings
from .session import session
from .turns import load_queue


def _held_by(s: Session, player_id: int | None, exclude_gift_id: int | None) -> Gift | None:
    """The other gift (if any) currently owned by this player."""
    if not player_id:
        return None
    return s.scalars(
        select(Gift).where(Gift.owner_id == player_id, Gift.id != exclude_gift_id)
    ).first()


def save_gift(gift_id: int, edit: GiftEdit) -> None:
    """Save the edited fields, including the owner chosen in the form."""
    with session() as s:
        gift = s.get_one(Gift, gift_id)
        gift.save(edit, _held_by(s, edit.owner_id, gift.id))


def unwrap(gift_id: int, edit: GiftEdit, player_id: int | None) -> None:
    """The player whose turn it is unwraps the gift and becomes its owner."""
    with session() as s:
        gift = s.get_one(Gift, gift_id)
        queue = load_queue(s)
        queue.require_turn(player_id)
        gift.unwrap_by(player_id, edit, _held_by(s, player_id, gift.id))
        queue.complete_for(player_id)


def steal(gift_id: int, edit: GiftEdit, player_id: int | None) -> None:
    """Move a gift to the player whose turn it is; the previous owner goes next."""
    with session() as s:
        gift = s.get_one(Gift, gift_id)
        queue = load_queue(s)
        queue.require_turn(player_id)
        phase = settings.phase(s)
        victim = gift.steal_by(
            player_id,
            edit,
            phase,
            settings.lock_enabled(s),
            _held_by(s, player_id, gift.id),
        )
        queue.complete_for(player_id)
        if victim is not None:  # an ownerless gift (released by admin) is a plain pickup
            kind = TurnKind.FINAL if phase.is_final else TurnKind.STEAL
            s.add(queue.push_front(victim, kind))


def release_gift(player_id: int, give_turn: bool = False) -> None:
    """Admin: take away the gift a player holds, optionally giving them the next turn."""
    with session() as s:
        gift = s.scalars(select(Gift).where(Gift.owner_id == player_id)).first()
        if gift is None:
            raise RuleError("That player doesn't hold a gift.")
        if give_turn and settings.phase(s).is_over:
            raise RuleError("The game is over.")
        gift.release()
        if give_turn:
            s.add(load_queue(s).push_front(player_id, TurnKind.MANUAL))
