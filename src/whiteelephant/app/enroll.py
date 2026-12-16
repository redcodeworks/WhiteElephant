"""Left pane: enroll a new player."""

import streamlit as st

from whiteelephant import db

from .state import flash


def render() -> None:
    st.subheader("Enroll a player")
    with st.form("enroll", clear_on_submit=True):
        name = st.text_input("Name")
        hint = st.text_area("Gift hint", height=80)
        if st.form_submit_button("Enroll", width="stretch"):
            try:
                db.enroll(name, hint)
                flash("success", f"Enrolled {name.strip()}.")
            except db.RuleError as e:
                flash("error", str(e))
            st.rerun()
