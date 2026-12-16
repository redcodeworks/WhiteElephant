"""Key/value settings and the game phase."""

from sqlmodel import Session

from whiteelephant.models import Phase, Setting

from .session import use_session


def get_setting(key: str, default: str, s: Session | None = None) -> str:
    with use_session(s) as s:
        row = s.get(Setting, key)
        return row.value if row else default


def set_setting(key: str, value, s: Session | None = None) -> None:
    with use_session(s) as s:
        s.merge(Setting(key=key, value=str(value)))


def lock_enabled(s: Session | None = None) -> bool:
    return get_setting("lock_enabled", "1", s) == "1"


def phase(s: Session | None = None) -> Phase:
    return Phase(get_setting("phase", Phase.MAIN, s))
