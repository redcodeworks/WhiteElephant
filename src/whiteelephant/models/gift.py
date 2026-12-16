from typing import Any

from sqlmodel import Field, Relationship, SQLModel

from whiteelephant import config
from whiteelephant.errors import RuleError

from .enums import Phase, StealBlock
from .player import Player
from .schemas import GiftEdit


def _player_fk() -> Any:
    return Field(default=None, foreign_key="players.id", ondelete="SET NULL")


def _player_rel(column: str):
    """A many-to-one link to a player, eagerly joined so detached objects stay usable."""
    return Relationship(sa_relationship_kwargs={"foreign_keys": f"Gift.{column}", "lazy": "joined"})


class Gift(SQLModel, table=True):
    __tablename__ = "gifts"

    id: int | None = Field(default=None, primary_key=True)
    gifter_id: int | None = _player_fk()
    hint: str = ""
    description: str = ""
    owner_id: int | None = _player_fk()
    prev_owner_id: int | None = _player_fk()
    steals: int = 0
    unwrapped: bool = False
    final_stolen: bool = False  # stolen during the final round

    gifter: Player | None = _player_rel("gifter_id")
    owner: Player | None = _player_rel("owner_id")
    prev_owner: Player | None = _player_rel("prev_owner_id")

    # ---- display helpers ----
    @property
    def gifter_name(self) -> str | None:
        return self.gifter.name if self.gifter else None

    @property
    def owner_name(self) -> str | None:
        return self.owner.name if self.owner else None

    @property
    def prev_owner_name(self) -> str | None:
        return self.prev_owner.name if self.prev_owner else None

    # ---- rules ----
    def is_locked(self, phase: Phase, lock_on: bool) -> bool:
        """Locked gifts (too many steals) can't be stolen again during the main game."""
        return lock_on and phase.is_main and self.steals >= config.MAX_STEALS

    def steal_blocker(self, phase: Phase, lock_on: bool) -> StealBlock | None:
        """Why this gift can't be stolen right now, or ``None`` if it can."""
        match phase:
            case Phase.OVER:
                return StealBlock.OVER
            case Phase.FINAL if self.final_stolen:
                return StealBlock.FINAL_STOLEN
            case Phase.MAIN if self.is_locked(phase, lock_on):
                return StealBlock.LOCKED
            case _:
                return None

    def check_stealable(self, phase: Phase, lock_on: bool, thief_id: int | None) -> None:
        match self.steal_blocker(phase, lock_on):
            case StealBlock.OVER:
                raise RuleError("The game is over.")
            case StealBlock.FINAL_STOLEN:
                raise RuleError("That gift was already stolen in the final round.")
            case StealBlock.LOCKED:
                raise RuleError(f"This gift is locked (stolen {config.MAX_STEALS} times).")
        match thief_id:
            case pid if not pid or pid == self.owner_id:
                raise RuleError("The current-turn player already owns this gift.")
            case pid if pid == self.prev_owner_id:
                raise RuleError("No stealing back immediately — it must go somewhere else first.")

    # ---- state changes (callers persist the session) ----
    def _apply(self, edit: GiftEdit, owner_id: int | None) -> None:
        self.gifter_id = edit.gifter_id
        self.hint = edit.hint
        self.description = edit.description
        self.owner_id = owner_id

    def save(self, edit: GiftEdit, held: Gift | None) -> None:
        """Apply the form, including the owner chosen in it. ``held``: gift that owner holds."""
        if edit.owner_id and not self.unwrapped:
            raise RuleError("Unwrap the gift before giving it an owner.")
        if edit.owner_id and held:
            raise RuleError("That player already holds another gift.")
        self._apply(edit, edit.owner_id)

    def unwrap_by(self, player_id: int | None, edit: GiftEdit, held: Gift | None) -> None:
        """The given player unwraps the gift and becomes its owner."""
        if not player_id:
            raise RuleError("Pick the owner before unwrapping.")
        if self.unwrapped:
            raise RuleError("That gift is already unwrapped.")
        if held:
            raise RuleError("That player already holds another gift.")
        self._apply(edit, player_id)
        self.unwrapped = True

    def steal_by(
        self,
        player_id: int | None,
        edit: GiftEdit,
        phase: Phase,
        lock_on: bool,
        held: Gift | None,
    ) -> int | None:
        """Move the gift to ``player_id``. Returns the previous owner (the victim), if any.

        ``held`` is the gift the thief already holds. In the final round the two gifts swap;
        otherwise holding a gift blocks the steal.
        """
        self.check_stealable(phase, lock_on, player_id)
        if held and not phase.is_final:
            raise RuleError("That player already holds another gift.")
        victim = self.owner_id
        self._apply(edit, player_id)
        self.prev_owner_id = victim
        if victim is not None:
            self.steals += 1
            self.final_stolen = self.final_stolen or phase.is_final
        if held:  # final-round swap: the thief's old gift goes to the victim
            held.owner_id = victim
            held.prev_owner_id = player_id
        return victim

    def release(self) -> None:
        """Admin: take the gift from its owner. It stays unwrapped but has no owner."""
        if self.owner_id is None:
            raise RuleError("That player doesn't hold a gift.")
        self.owner_id = self.prev_owner_id = None
