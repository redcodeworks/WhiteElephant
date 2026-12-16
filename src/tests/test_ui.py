"""The real page, driven headlessly with Streamlit's AppTest (simulated clicks and typing)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from whiteelephant import db

MAIN = str(Path(__file__).resolve().parents[1] / "main.py")


@pytest.fixture
def at(tmp_path, monkeypatch) -> AppTest:
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "ui.db"))
    return AppTest.from_file(MAIN, default_timeout=30).run()


def click(at: AppTest, label: str) -> None:
    buttons = [*at.button, *at.form_submit_button]
    next(b for b in buttons if b.label == label).click()
    at.run()


def enroll(at: AppTest, name: str, hint: str = "a hint") -> None:
    next(t for t in at.text_input if t.label == "Name").set_value(name)
    next(t for t in at.text_area if t.label == "Gift hint").set_value(hint)
    click(at, "Enroll")


def select(at: AppTest, gift_id: int) -> None:
    at.button(key=f"sel_{gift_id}").click()
    at.run()


def act(at: AppTest, gift_id: int, label: str) -> None:
    """Select a tile, type the item (as the host would), and click Unwrap/Steal."""
    select(at, gift_id)
    at.text_input(key=f"desc_{gift_id}").set_value(f"item-{gift_id}")
    click(at, label)


def banner(at: AppTest) -> str:
    return next(m.value for m in at.markdown if m.value.startswith("### 👉"))


def messages(widgets) -> str:
    return " | ".join(w.value for w in widgets)


def start(at: AppTest, *names: str) -> list[int]:
    for name in names:
        enroll(at, name)
    assert not at.exception
    return [g.id for g in db.gifts()]


def test_full_game_through_the_ui(at):
    a, b, c, d = start(at, "Ann", "Bo", "Cy", "Di")
    assert len([x for x in at.button if x.key and x.key.startswith("sel_")]) == 4
    assert "Ann" in banner(at)

    act(at, a, "Unwrap")
    assert "Ann unwrapped it!" in messages(at.success)
    assert "Bo" in banner(at)

    act(at, a, "Steal")  # Bo steals Ann's gift; Ann goes next
    assert "Bo stole it! Ann goes next." in messages(at.success)
    assert "Ann" in banner(at) and "stolen from" in banner(at)
    assert db.gifts()[0].owner_name == "Bo" and db.gifts()[0].steals == 1

    act(at, c, "Unwrap")  # Ann's follow-up turn
    act(at, d, "Unwrap")  # Cy
    assert "Di" in banner(at)
    act(at, b, "Unwrap")  # Di
    assert not at.exception and not [x for x in at.markdown if x.value.startswith("### 👉")]

    click(at, "🏁 Start final round")
    assert "Di" in banner(at)  # reverse of the original order
    for _ in range(4):
        click(at, "Skip turn")
    at.checkbox(key="confirm_end").check().run()
    click(at, "End the game")
    assert "Game over" in messages(at.success)
    assert db.phase() == "over" and not at.exception


def test_invalid_steal_back_shows_error_and_changes_nothing(at):
    a, *_ = start(at, "Ann", "Bo", "Cy")
    act(at, a, "Unwrap")
    act(at, a, "Steal")  # Bo steals; Ann's follow-up turn
    before = [(g.owner_id, g.steals, g.prev_owner_id) for g in db.gifts()]
    queue = [t.name for t in db.turns() if t.pending]

    act(at, a, "Steal")  # Ann tries to steal it straight back
    assert "stealing back" in messages(at.error)
    assert [(g.owner_id, g.steals, g.prev_owner_id) for g in db.gifts()] == before
    assert [t.name for t in db.turns() if t.pending] == queue


def test_enroll_validation_messages(at):
    enroll(at, "   ")
    assert "Name is required." in messages(at.error)
    enroll(at, "Ann")
    enroll(at, "ann")
    assert "already enrolled" in messages(at.error)
    assert [p.name for p in db.players()] == ["Ann"]


def test_markdown_in_text_does_not_break_the_page(at):
    enroll(at, "Ann", "*bold* $x$ _it_ <b>\\ 🎁 " + "long " * 150)
    assert not at.exception
    tile = next(m.value for m in at.markdown if "Hint:" in m.value)
    assert "\\*bold\\*" in tile and "\\$x\\$" in tile


def test_fresh_session_resumes_the_game(at, tmp_path):
    a, *_ = start(at, "Ann", "Bo")
    act(at, a, "Unwrap")
    again = AppTest.from_file(MAIN, default_timeout=30).run()
    assert not again.exception
    assert banner(again) == banner(at)
    assert again.session_state.selected is None


def test_remove_gift_gives_the_owner_the_next_turn_by_default(at):
    a, *_ = start(at, "Ann", "Bo", "Cy")
    act(at, a, "Unwrap")
    assert "Bo" in banner(at)

    click(at, "Remove gift from owner")  # checkbox "Give the owner the next turn" defaults to on
    assert "They go next" in messages(at.success)
    assert "Ann" in banner(at) and "inserted" in banner(at)
    assert db.gifts()[0].owner_id is None


def test_end_game_warns_about_players_without_a_gift(at):
    a, b, c = start(at, "Ann", "Bo", "Cy")
    for gift in (a, b, c):
        act(at, gift, "Unwrap")
    at.checkbox(key="rel_turn").uncheck().run()
    click(at, "Remove gift from owner")  # Ann (first holder) loses her gift, no follow-up turn
    click(at, "🏁 Start final round")
    assert "Players without a gift: Ann" in messages(at.warning)
    assert next(c for c in at.checkbox if c.key == "confirm_end").label == "End anyway"

    # fix it: Ann takes the ownerless gift on her own turn, and the warning disappears
    click(at, "Skip turn")
    click(at, "Skip turn")
    act(at, a, "Steal")
    assert not at.warning


# ---- regressions for the UI-simulation findings ----
def test_stealing_an_ownerless_gift_says_picked_up_not_none(at):
    a, *_ = start(at, "Ann", "Bo", "Cy")
    act(at, a, "Unwrap")
    at.checkbox(key="rel_turn").uncheck().run()
    click(at, "Remove gift from owner")
    act(at, a, "Steal")  # Bo claims the ownerless gift
    message = messages(at.success)
    assert "Bo picked it up." in message and "None" not in message


def test_player_names_are_escaped_everywhere(at):
    start(at, "$x$", "*b*")
    assert "Enrolled \\*b\\*." in messages(at.success)
    assert banner(at) == "### 👉 \\$x\\$"
    assert any(m.value == "2. \\*b\\*" for m in at.markdown)


def test_enrollment_closes_when_the_final_round_starts_and_reopens_after_reset(at):
    a, b = start(at, "Ann", "Bo")
    act(at, a, "Unwrap")
    act(at, b, "Unwrap")
    click(at, "🏁 Start final round")
    assert next(x for x in at.form_submit_button if x.label == "Enroll").disabled

    click(at, "Skip turn")
    click(at, "Skip turn")
    at.checkbox(key="confirm_end").check().run()
    click(at, "End the game")
    assert db.phase() == "over"
    assert not [x for x in at.button if x.label == "Skip turn"]
    assert [p.name for p in db.players()] == ["Ann", "Bo"]

    at.checkbox(key="reset_confirm").check().run()
    click(at, "Reset")
    enroll(at, "Late")
    assert [p.name for p in db.players()] == ["Ann", "Bo", "Late"]


def test_unsaved_edits_survive_switching_tiles_and_are_cleared_by_reset(at):
    a, b = start(at, "Ann", "Bo")
    select(at, a)
    at.text_input(key=f"desc_{a}").set_value("draft for A").run()
    at.text_area(key=f"hint_{a}").set_value("edited hint").run()
    select(at, b)
    assert at.text_input(key=f"desc_{b}").value == ""  # nothing leaks between gifts
    select(at, a)
    assert at.text_input(key=f"desc_{a}").value == "draft for A"
    assert at.text_area(key=f"hint_{a}").value == "edited hint"
    assert db.gifts()[0].description == ""  # still unsaved

    at.checkbox(key="reset_confirm").check().run()
    click(at, "Reset")
    select(at, a)
    assert at.text_input(key=f"desc_{a}").value == ""


# ---- two sessions on one database / host misuse ----
def test_a_stale_tab_cannot_unwrap_an_already_unwrapped_gift(at):
    a, *_ = start(at, "Ann", "Bo", "Cy")
    other = AppTest.from_file(MAIN, default_timeout=30).run()
    select(at, a)
    select(other, a)  # both tabs now show gift A as wrapped, Ann's turn

    click(at, "Unwrap")  # tab 1 unwraps it for Ann
    before = (
        [(g.owner_id, g.unwrapped) for g in db.gifts()],
        [t.name for t in db.turns() if t.pending],
    )

    # Tab 2 still shows the old page. Every click re-renders from the database, so the stale
    # "Unwrap" button no longer exists and the click does nothing.
    next(b for b in other.button if b.label == "Unwrap").click()
    other.run()
    assert not other.exception
    after = (
        [(g.owner_id, g.unwrapped) for g in db.gifts()],
        [t.name for t in db.turns() if t.pending],
    )
    assert after == before


@pytest.mark.xfail(
    strict=True, reason="gap: Save lets you set an owner on a gift that is still wrapped"
)
def test_save_cannot_assign_an_owner_to_a_wrapped_gift(at):
    a, *_ = start(at, "Ann", "Bo")
    select(at, a)
    owner = next(s for s in at.selectbox if s.key and s.key.startswith(f"owner_{a}_"))
    owner.set_value("Bo")
    click(at, "Save")
    assert db.gifts()[0].owner_id is None or db.gifts()[0].unwrapped
