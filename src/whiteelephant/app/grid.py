"""Center pane: the grid of clickable gift tiles."""

from itertools import batched

import streamlit as st

from whiteelephant import config
from whiteelephant.models import Gift

from .context import Ctx
from .formatting import esc

COLS = 4


def render(ctx: Ctx) -> None:
    st.subheader(f"Gifts ({len(ctx.gifts)})")
    for row in batched(ctx.gifts, COLS, strict=False):
        for col, gift in zip(st.columns(COLS), row, strict=False):
            _tile(col, ctx, gift)


def _tile_text(ctx: Ctx, g: Gift) -> tuple[str, str]:
    """Return (hint/item line, remaining info lines) as markdown."""
    gifter = f"**Gifter:** {esc(g.gifter_name or '?')}"
    match g.unwrapped:
        case False:
            return f"🎁 **Hint:** {esc(g.hint) or '_(none)_'}", gifter
        case True:
            locked = g.is_locked(ctx.phase, ctx.lock_on)
            marks = (" 🔒" if locked else "") + (" ✋" if g.final_stolen else "")
            info = [
                gifter,
                f"**Owner:** {esc(g.owner_name or '—')}",
                f"**Steals:** {g.steals}{marks}",
            ]
            return f"🎀 **Item:** {esc(g.description) or '_(not entered)_'}", "  \n".join(info)


def _tile(col, ctx: Ctx, g: Gift) -> None:
    selected = st.session_state.selected == g.id
    main, info = _tile_text(ctx, g)
    key = f"{'tilesel' if selected else 'tile'}_{g.id}"
    with col.container(border=True, height=config.TILE_HEIGHT, key=key):
        with st.container(key=f"main_{g.id}"):
            st.markdown(main)
        st.markdown(info)
        # Invisible button stretched over the tile by CSS (see styles.py).
        if st.button("Select", key=f"sel_{g.id}", width="stretch"):
            st.session_state.selected = g.id
            st.rerun()
