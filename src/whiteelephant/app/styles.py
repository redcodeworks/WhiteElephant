"""Custom CSS: clickable fixed-height gift tiles."""

import streamlit as st

CSS = """
<style>
/* native bordered, fixed-height container supplies size, border and padding */
[class*="st-key-tile_"], [class*="st-key-tilesel_"] {position: relative; min-width: 0;}
[class*="st-key-tilesel_"] {
    outline: 3px solid #ff4b4b; outline-offset: -2px; border-radius: .5rem;}
[class*="st-key-tile_"]:hover {
    outline: 2px solid #ff4b4b; outline-offset: -2px; border-radius: .5rem;}
/* tile height (TILE_HEIGHT) = 2rem padding + 3 lines (hint/item) + 1 blank line + 3 info lines
   + slack, at 1.6rem per line */
[class*="st-key-tile_"] p, [class*="st-key-tilesel_"] p {
    overflow-wrap: anywhere; word-break: break-word; margin: 0; line-height: 1.6rem;}
[class*="st-key-tile_"] [data-testid="stVerticalBlock"], [class*="st-key-tilesel_"],
[class*="st-key-tile_"] {gap: 0 !important;}
/* hint / item: at most 3 lines, then one blank line before the other info */
[class*="st-key-main_"] {margin-bottom: 1.6rem;}
[class*="st-key-main_"] p {
    display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;}
/* invisible button stretched over the whole tile = clickable tile */
[class*="st-key-tile_"] [data-testid="stElementContainer"]:has(button),
[class*="st-key-tilesel_"] [data-testid="stElementContainer"]:has(button) {
    position: absolute; inset: 0; z-index: 5; width: 100% !important; height: 100% !important;}
[class*="st-key-tile_"] [data-testid="stButton"],
[class*="st-key-tilesel_"] [data-testid="stButton"] {
    width: 100% !important; height: 100% !important;}
[class*="st-key-tile_"] button, [class*="st-key-tilesel_"] button {
    width: 100% !important; height: 100% !important; min-height: 100% !important;
    opacity: 0; cursor: pointer;}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
