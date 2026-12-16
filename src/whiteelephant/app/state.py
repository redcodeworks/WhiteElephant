"""Session state helpers: selection, flash messages, and running DB actions."""

import streamlit as st

from whiteelephant import db


def init_state() -> None:
    st.session_state.setdefault("selected", None)
    st.session_state.setdefault("flash", None)


def flash(kind: str, msg: str) -> None:
    """Queue a message ('success' | 'error' | ...) to show on the next render."""
    st.session_state.flash = (kind, msg)


def show_flash() -> None:
    match st.session_state.flash:
        case ("success", msg):
            st.success(msg)
        case ("error", msg):
            st.error(msg)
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
    flash("success", "Game reset.")
