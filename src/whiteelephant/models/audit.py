"""Is the game in a sensible end state? Pure checks, no database access."""

from collections.abc import Iterable

from .gift import Gift
from .player import Player


def game_problems(players: Iterable[Player], gifts: Iterable[Gift]) -> list[str]:
    """Human-readable reasons the game should not be ended yet (empty list: all good)."""
    gifts = list(gifts)
    holders = {g.owner_id for g in gifts if g.owner_id}
    giftless = [p.name for p in players if p.id not in holders]
    wrapped = sum(not g.unwrapped for g in gifts)
    ownerless = sum(g.unwrapped and g.owner_id is None for g in gifts)
    checks = [
        (giftless, f"Players without a gift: {', '.join(giftless)}"),
        (wrapped, f"{wrapped} gift(s) still wrapped"),
        (ownerless, f"{ownerless} unwrapped gift(s) with no owner"),
    ]
    return [message for failed, message in checks if failed]
