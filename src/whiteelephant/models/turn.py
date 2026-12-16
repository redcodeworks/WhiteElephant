from sqlmodel import Field, Relationship, SQLModel

from .enums import TurnKind
from .player import Player


class Turn(SQLModel, table=True):
    __tablename__ = "turns"

    id: int | None = Field(default=None, primary_key=True)
    player_id: int = Field(foreign_key="players.id", ondelete="CASCADE")
    seq: int
    kind: str = TurnKind.INITIAL
    done: bool = False

    player: Player = Relationship(sa_relationship_kwargs={"lazy": "joined"})

    @property
    def name(self) -> str:
        return self.player.name

    @property
    def pending(self) -> bool:
        return not self.done
