"""Left pane: turn order, skip/shuffle, and final-round controls."""

import streamlit as st

from whiteelephant import db
from whiteelephant.models import Phase, TurnKind

from .context import Ctx
from .formatting import esc
from .state import run


def _tag(kind: str) -> str:
    match kind:
        case TurnKind.STEAL:
            return " ↩ _(stolen from)_"
        case TurnKind.MANUAL:
            return " ✎ _(inserted)_"
        case _:
            return ""


def render(ctx: Ctx) -> None:
    st.subheader("Turn order")
    pending = ctx.pending
    if not pending:
        st.caption("No pending turns." if ctx.turns else "Enroll players to begin.")
    for i, t in enumerate(pending):
        match i:
            case 0:
                st.markdown(f"### 👉 {esc(t.name)}{_tag(t.kind)}")
            case _:
                st.markdown(f"{i + 1}. {esc(t.name)}{_tag(t.kind)}")

    if pending:
        c1, c2 = st.columns(2)
        if c1.button("Skip turn", help="Mark the current turn done without a gift action"):
            run(db.skip_turn, pending[0].id)
        if c2.button("Shuffle", help="Randomize the remaining original turns"):
            run(db.shuffle_pending)

    _phase_controls(ctx)

    if ctx.done:
        with st.expander(f"Completed turns ({len(ctx.done)})"):
            st.markdown(
                "\n".join(
                    f"- {esc(t.name)}" + (" ↩" if t.kind == TurnKind.STEAL else "")
                    for t in ctx.done
                )
            )


def _phase_controls(ctx: Ctx) -> None:
    match ctx.phase:
        case Phase.FINAL:
            st.info(
                "🏁 **Final round** — turns run in reverse of the original order. On your turn, "
                "swap for any opened gift (Steal) or skip. Anyone who loses a gift goes next and "
                "may steal from someone not yet stolen from (✋). No steal limit."
            )
            problems = ctx.problems
            if problems:
                st.warning(
                    "**The game isn't in a finished state:**\n\n"
                    + "\n".join(f"- {p}" for p in problems)
                    + "\n\nFix it with *Insert turn*, *Steal* or *Save*, or end the game anyway."
                )
            sure = st.checkbox("End anyway" if problems else "Confirm", key="confirm_end")
            if st.button("End the game", disabled=not sure):
                run(db.end_game, ok="Game over!")
        case Phase.OVER:
            st.success("🎉 Game over — enjoy your gifts!")
        case Phase.MAIN if ctx.gifts and not ctx.pending:
            if st.button("🏁 Start final round", type="primary", width="stretch"):
                run(db.start_final_round)
