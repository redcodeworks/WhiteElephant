"""Right pane: details of the selected gift."""

import streamlit as st

from whiteelephant import config, db
from whiteelephant.models import Gift, GiftEdit, StealBlock, Turn

from .context import Ctx
from .state import run


def render(ctx: Ctx) -> None:
    st.subheader("Details")
    g = next((x for x in ctx.gifts if x.id == st.session_state.selected), None)
    if g is None:
        st.info("Select a gift tile.")
        return

    opts = ["", *ctx.names]
    gifter = st.selectbox(
        "Gifter",
        opts,
        index=opts.index(g.gifter_name) if g.gifter_name in opts else 0,
        key=f"gifter_{g.id}",
    )
    hint = st.text_area("Hint", g.hint, key=f"hint_{g.id}", height=90)
    desc = st.text_input("Item description", g.description, key=f"desc_{g.id}")
    owner = st.selectbox(
        "Current owner",
        opts,
        index=opts.index(g.owner_name) if g.owner_name in opts else 0,
        key=f"owner_{g.id}_{g.owner_name}",
    )
    limit = f" / {config.MAX_STEALS}" if ctx.lock_on and ctx.phase.is_main else ""
    prev = f" · previously held by {g.prev_owner_name}" if g.prev_owner_name else ""
    st.caption(f"Steals: **{g.steals}**{limit}{prev}")

    cur = ctx.current_turn
    match cur:
        case Turn():
            st.caption(f"Unwrap / Steal goes to the current turn: **{cur.name}**")
        case None:
            st.caption("No current turn — Unwrap / Steal unavailable.")

    edit = GiftEdit(
        gifter_id=ctx.id_by_name.get(gifter),
        hint=hint,
        description=desc,
        owner_id=ctx.id_by_name.get(owner),
    )
    turn_args = (g.id, edit, cur.player_id if cur else None)

    b1, b2 = st.columns(2)
    if b1.button("Save", width="stretch"):
        run(db.save_gift, g.id, edit, ok="Saved.")
    match g.unwrapped:
        case False:
            if b2.button("Unwrap", type="primary", width="stretch", disabled=not cur):
                run(db.unwrap, *turn_args, ok=f"{cur.name} unwrapped it!")
        case True:
            _steal_button(ctx, g, cur, turn_args, b2)

    with st.expander("Danger zone"):
        if g.gifter_name and st.button(f"Remove {g.gifter_name} and their gift"):
            st.session_state.selected = None
            run(db.remove_player, g.gifter_id, ok="Removed.")


def _steal_button(ctx: Ctx, g: Gift, cur: Turn | None, turn_args, container) -> None:
    blocker = g.steal_blocker(ctx.phase, ctx.lock_on)
    if container.button(
        "Steal", type="primary", width="stretch", disabled=not cur or blocker is not None
    ):
        run(db.steal, *turn_args, ok=f"{cur.name} stole it! {g.owner_name} goes next.")
    match blocker:
        case StealBlock.LOCKED:
            st.caption("🔒 Locked — can't be stolen again.")
        case StealBlock.FINAL_STOLEN:
            st.caption("✋ Already stolen in the final round.")
