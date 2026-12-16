import re

_SPECIALS = re.compile(r"([\\`*_{}\[\]<>#~$|])")


def esc(text) -> str:
    """Escape markdown/LaTeX specials in user text and collapse newlines."""
    return _SPECIALS.sub(r"\\\1", " ".join(str(text).split()))
