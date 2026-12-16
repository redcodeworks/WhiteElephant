"""Session state helpers: selection, flash messages, and running DB actions."""

import streamlit as st

from whiteelephant import db

from .formatting import esc

# Session-state keys of the details-pane widgets (one set per gift).
EDIT_PREFIXES = ("gifter_", "hint_", "desc_", "owner_")


def init_state() -> None:
    st.session_state.setdefault("selected", None)
    st.session_state.setdefault("flash", None)
    # Streamlit drops the state of widgets that were not drawn in a run, which would discard
    # unsaved edits when you click another tile. Re-assigning the values keeps them alive.
    for key in [k for k in st.session_state if k.startswith(EDIT_PREFIXES)]:
        st.session_state[key] = st.session_state[key]


def clear_edits() -> None:
    """Forget all unsaved details-pane edits (e.g. after a reset)."""
    for key in [k for k in st.session_state if k.startswith(EDIT_PREFIXES)]:
        del st.session_state[key]


def flash(kind: str, msg: str) -> None:
    """Queue a message ('success' | 'error' | ...) to show on the next render."""
    st.session_state.flash = (kind, msg)


def show_flash() -> None:
    match st.session_state.flash:
        case ("success", msg):
            st.success(esc(msg))  # messages contain player names: never render them as markdown
        case ("error", msg):
            st.error(esc(msg))
    st.session_state.flash = None


def run(action, *args, ok: str = "") -> None:
    """Run a DB action, flash the outcome, and rerun the script."""
    try:
        action(*args)
        if ok:
            flash("success", ok)
    except db.RuleError as e:
        flash("error", str(e))
    st.rerun()


def do_reset(wipe: bool) -> None:
    """on_click callback: runs before widgets are created, so it may clear the confirm checkbox."""
    db.reset_game(wipe)
    st.session_state.selected = None
    st.session_state.reset_confirm = False
    clear_edits()
    flash("success", "Game reset.")
