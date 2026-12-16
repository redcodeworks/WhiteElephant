"""Left pane: admin settings popover."""

import streamlit as st

from whiteelephant import config, db
from whiteelephant.models import InsertMode

from .context import Ctx
from .state import do_reset, run

POSITIONS = {
    "Before current turn": InsertMode.BEFORE,
    "After current turn": InsertMode.AFTER,
}
RESET_KEEP = "Reset game (keep players & hints)"
RESET_WIPE = "Wipe everything (remove all players)"


def render(ctx: Ctx) -> None:
    with st.popover("⚙️ Admin settings", width="stretch"):
        _insert_turn(ctx)
        st.divider()
        _release_gift(ctx)
        st.divider()
        _lock_toggle(ctx)
        st.divider()
        _reset()


def _insert_turn(ctx: Ctx) -> None:
    st.markdown("**Insert into turn order**")
    if not ctx.names:
        st.caption("No players enrolled.")
        return
    who = st.selectbox("Player", ctx.names, key="ins_who")
    pos = st.radio("Position", list(POSITIONS), key="ins_pos")
    if st.button("Insert turn", width="stretch"):
        run(
            db.insert_turn,
            ctx.id_by_name[who],
            POSITIONS[pos],
            ok=f"Inserted a turn for {who}.",
        )


def _release_gift(ctx: Ctx) -> None:
    st.markdown("**Remove a player's gift**")
    holders = [g for g in ctx.gifts if g.owner_name]
    if not holders:
        st.caption("No one currently holds a gift.")
        return
    labels = {f"{g.owner_name} — {g.description or g.hint[:30] or 'gift'}": g for g in holders}
    pick = st.selectbox("Owner", list(labels), key="rel_who")
    st.caption("The gift stays unwrapped but ownerless; the next Steal just claims it.")
    give_turn = st.checkbox("Give the owner the next turn", value=True, key="rel_turn")
    if st.button("Remove gift from owner", width="stretch"):
        run(
            db.release_gift,
            labels[pick].owner_id,
            give_turn,
            ok="Gift removed from its owner." + (" They go next." if give_turn else ""),
        )


def _lock_toggle(ctx: Ctx) -> None:
    new_lock = st.toggle(
        f"Lock gifts after {config.MAX_STEALS} steals",
        value=ctx.lock_on,
        disabled=not ctx.phase.is_main,
    )
    if new_lock != ctx.lock_on:
        db.set_setting("lock_enabled", "1" if new_lock else "0")
        st.rerun()


def _reset() -> None:
    st.markdown("**Reset game**")
    wipe = st.radio("Reset type", [RESET_KEEP, RESET_WIPE], key="reset_type")
    sure = st.checkbox("Yes, I really want to reset", key="reset_confirm")
    st.button(
        "Reset",
        type="primary",
        disabled=not sure,
        width="stretch",
        on_click=do_reset,
        args=(wipe == RESET_WIPE,),
    )
