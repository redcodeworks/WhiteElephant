"""Page layout: three panes (turn order, gift grid, details)."""

import streamlit as st

from whiteelephant import db
from whiteelephant.app import admin, details, enroll, grid, styles, turn_order
from whiteelephant.app.context import Ctx
from whiteelephant.app.state import init_state, show_flash


def render() -> None:
    """Render the whole app. Called on every Streamlit rerun."""
    st.set_page_config(page_title="White Elephant", page_icon="🎁", layout="wide")
    db.init()
    styles.inject()
    init_state()

    ctx = Ctx.load()
    show_flash()

    st.title("🎁 White Elephant")
    left, mid, right = st.columns([1.1, 3, 1.7], gap="large")

    with left:
        turn_order.render(ctx)
        st.divider()
        enroll.render(ctx)
        admin.render(ctx)
    with mid:
        grid.render(ctx)
    with right:
        details.render(ctx)
