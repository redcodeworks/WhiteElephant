"""Right pane: details of the selected gift."""

import streamlit as st

from whiteelephant import config, db
from whiteelephant.models import Gift, GiftEdit, StealBlock, Turn

from .context import Ctx
from .formatting import esc
from .state import run


def _seed(key: str, value: str, options: list[str] | None = None) -> None:
    """Set a widget's state once; re-seed if the stored value is no longer a valid choice."""
    if key not in st.session_state or (
        options is not None and st.session_state[key] not in options
    ):
        st.session_state[key] = value


def render(ctx: Ctx) -> None:
    st.subheader("Details")
    g = next((x for x in ctx.gifts if x.id == st.session_state.selected), None)
    if g is None:
        st.info("Select a gift tile.")
        return

    opts = ["", *ctx.names]
    owner_key = f"owner_{g.id}_{g.owner_name}"
    _seed(f"gifter_{g.id}", g.gifter_name or "", opts)
    _seed(f"hint_{g.id}", g.hint)
    _seed(f"desc_{g.id}", g.description)
    _seed(owner_key, g.owner_name or "", opts)
    gifter = st.selectbox("Gifter", opts, key=f"gifter_{g.id}")
    hint = st.text_area("Hint", key=f"hint_{g.id}", height=90)
    desc = st.text_input("Item description", key=f"desc_{g.id}")
    owner = st.selectbox("Current owner", opts, key=owner_key)
    limit = f" / {config.MAX_STEALS}" if ctx.lock_on and ctx.phase.is_main else ""
    prev = f" · previously held by {esc(g.prev_owner_name)}" if g.prev_owner_name else ""
    st.caption(f"Steals: **{g.steals}**{limit}{prev}")

    cur = ctx.current_turn
    match cur:
        case Turn():
            st.caption(f"Unwrap / Steal goes to the current turn: **{esc(cur.name)}**")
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
        if g.gifter_name and st.button(f"Remove {esc(g.gifter_name)} and their gift"):
            st.session_state.selected = None
            run(db.remove_player, g.gifter_id, ok="Removed.")


def _steal_button(ctx: Ctx, g: Gift, cur: Turn | None, turn_args, container) -> None:
    blocker = g.steal_blocker(ctx.phase, ctx.lock_on)
    if container.button(
        "Steal", type="primary", width="stretch", disabled=not cur or blocker is not None
    ):
        victim = g.owner_name
        ok = f"{cur.name} stole it! {victim} goes next." if victim else f"{cur.name} picked it up."
        run(db.steal, *turn_args, ok=ok)
    match blocker:
        case StealBlock.LOCKED:
            st.caption("🔒 Locked — can't be stolen again.")
        case StealBlock.FINAL_STOLEN:
            st.caption("✋ Already stolen in the final round.")
