"""Pydantic input models: validate and normalize what the UI sends to the database layer."""

from pydantic import BaseModel, field_validator


class PlayerCreate(BaseModel):
    name: str
    hint: str = ""

    @field_validator("name", "hint", mode="before")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value

    @field_validator("name")
    @classmethod
    def _name_required(cls, value: str) -> str:
        if not value:
            raise ValueError("Name is required.")
        return value


class GiftEdit(BaseModel):
    """Editable gift fields from the details pane."""

    gifter_id: int | None = None
    hint: str = ""
    description: str = ""
    owner_id: int | None = None

    @field_validator("hint", "description", mode="before")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value
