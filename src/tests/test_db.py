"""End-to-end through the SQLite layer, on a throwaway database."""

import pytest

from whiteelephant import config, db
from whiteelephant.models import GiftEdit, Phase


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    assert config.database_path().parent == tmp_path
    db.init()


def edit(gift) -> GiftEdit:
    return GiftEdit(gifter_id=gift.gifter_id, hint=gift.hint, description=f"item {gift.id}")


def pending():
    return [(t.name, t.kind) for t in db.turns() if t.pending]


def test_enroll_validation():
    with pytest.raises(db.RuleError, match="required"):
        db.enroll("   ", "x")
    db.enroll("Ann", "  a hint ")
    with pytest.raises(db.RuleError, match="already enrolled"):
        db.enroll("ann", "")
    assert db.gifts()[0].hint == "a hint"


def test_full_game():
    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo", "Cy")}
    a, b, c = db.gifts()
    db.unwrap(a.id, edit(a), ids["Ann"])
    db.unwrap(b.id, edit(b), ids["Bo"])
    assert pending() == [("Cy", "initial")]

    db.steal(a.id, edit(a), ids["Cy"])  # Cy steals from Ann; Ann goes next
    assert pending() == [("Ann", "steal")]
    assert db.gifts()[0].owner_name == "Cy"

    db.unwrap(c.id, edit(c), ids["Ann"])
    assert db.phase() is Phase.MAIN and not pending()

    db.start_final_round()
    assert pending() == [("Cy", "final"), ("Bo", "final"), ("Ann", "final")]
    db.steal(b.id, edit(b), ids["Cy"])  # final-round swap
    owners = {g.id: g.owner_name for g in db.gifts()}
    assert owners == {a.id: "Bo", b.id: "Cy", c.id: "Ann"}  # Cy's old gift went to Bo

    db.end_game()
    assert db.phase() is Phase.OVER and not pending()
    db.reset_game()
    assert db.phase() is Phase.MAIN and len(pending()) == 3
    assert all(not g.unwrapped and g.owner_id is None for g in db.gifts())


def test_lock_toggle_and_release():
    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo", "Cy")}
    a, *_ = db.gifts()
    db.unwrap(a.id, edit(a), ids["Ann"])
    db.release_gift(ids["Ann"])
    assert db.gifts()[0].owner_id is None
    with pytest.raises(db.RuleError):
        db.release_gift(ids["Ann"])
    db.set_setting("lock_enabled", "0")
    assert not db.lock_enabled()


def test_remove_player_cascades():
    pid = db.enroll("Ann", "h")
    db.enroll("Bo", "h")
    db.remove_player(pid)
    assert [p.name for p in db.players()] == ["Bo"]
    assert len(db.gifts()) == 1 and len(db.turns()) == 1


def test_missing_database_and_folders_are_created(tmp_path, monkeypatch):
    path = tmp_path / "does" / "not" / "exist" / "new.db"
    monkeypatch.setenv("DATABASE_PATH", str(path))
    assert not path.exists()
    db.init()
    assert path.exists()
    db.enroll("Ann", "h")  # tables exist and are usable
    assert [p.name for p in db.players()] == ["Ann"]


def test_replacing_a_turn_is_not_supported():
    pid = db.enroll("Ann", "h")
    with pytest.raises(db.RuleError, match="Unknown position"):
        db.insert_turn(pid, "replace")
    assert len(db.turns()) == 1


def test_release_gift_can_give_the_owner_the_next_turn():
    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo", "Cy")}
    a, *_ = db.gifts()
    db.unwrap(a.id, edit(a), ids["Ann"])
    assert pending() == [("Bo", "initial"), ("Cy", "initial")]

    db.release_gift(ids["Ann"], give_turn=True)
    assert pending() == [("Ann", "manual"), ("Bo", "initial"), ("Cy", "initial")]
    assert db.gifts()[0].owner_id is None

    with pytest.raises(db.RuleError):
        db.release_gift(ids["Ann"], give_turn=True)


def test_release_gift_without_turn_leaves_the_queue_alone():
    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo")}
    a, *_ = db.gifts()
    db.unwrap(a.id, edit(a), ids["Ann"])
    before = pending()
    db.release_gift(ids["Ann"])
    assert pending() == before


def test_enrollment_is_closed_after_the_final_round_starts():
    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo")}
    a, b = db.gifts()
    db.unwrap(a.id, edit(a), ids["Ann"])
    db.unwrap(b.id, edit(b), ids["Bo"])
    db.start_final_round()
    with pytest.raises(db.RuleError, match="closed"):
        db.enroll("Late", "h")
    db.end_game()
    with pytest.raises(db.RuleError, match="closed"):
        db.enroll("Late", "h")
    db.reset_game()
    db.enroll("Late", "h")
    assert [p.name for p in db.players()] == ["Ann", "Bo", "Late"]


# ---- API hardening (not reachable from the page, which always re-renders from the database) ----
@pytest.mark.xfail(strict=True, reason="gap: unwrap() doesn't check the gift is still wrapped")
def test_api_unwrap_of_an_unwrapped_gift_is_rejected():
    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo", "Cy")}
    a, *_ = db.gifts()
    db.unwrap(a.id, edit(a), ids["Ann"])
    queue = pending()
    with pytest.raises(db.RuleError):
        db.unwrap(a.id, edit(a), ids["Ann"])
    assert pending() == queue  # Bo's turn must not be consumed


@pytest.mark.xfail(strict=True, reason="gap: steal()/unwrap() don't check it is the player's turn")
def test_api_acting_out_of_turn_is_rejected():
    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo", "Cy")}
    a, b, c = db.gifts()
    with pytest.raises(db.RuleError):
        db.unwrap(c.id, edit(c), ids["Cy"])  # it is Ann's turn


# ---- removing players mid-game ----
def finish_greedily():
    """Play the rest of the game with the simplest legal moves; must never raise."""
    for _ in range(500):
        if db.phase() == "over":
            return
        cur = next((t for t in db.turns() if t.pending), None)
        if cur is None:
            db.start_final_round() if db.phase() == "main" else db.end_game()
            continue
        held = any(g.owner_id == cur.player_id for g in db.gifts())
        wrapped = [g for g in db.gifts() if not g.unwrapped]
        if db.phase() == "main" and wrapped and not held:
            db.unwrap(wrapped[0].id, edit(wrapped[0]), cur.player_id)
        else:
            db.skip_turn(cur.id)
    raise AssertionError("game did not finish")


def foreign_key_problems() -> list:
    import sqlite3

    from whiteelephant import config

    with sqlite3.connect(config.database_path()) as c:
        return c.execute("PRAGMA foreign_key_check").fetchall()


def test_removing_the_current_player_hands_the_turn_to_the_next():
    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo", "Cy")}
    db.remove_player(ids["Ann"])
    assert pending() == [("Bo", "initial"), ("Cy", "initial")]
    assert len(db.gifts()) == 2 and foreign_key_problems() == []
    finish_greedily()


def test_removing_a_player_who_holds_a_gift_leaves_it_ownerless_and_flagged():
    from whiteelephant.models import game_problems

    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo", "Cy")}
    a, b, c = db.gifts()
    db.unwrap(c.id, edit(c), ids["Ann"])  # Ann holds Cy's gift
    db.remove_player(ids["Ann"])  # removes Ann, her own gift tile (a) and her turns
    assert {g.id for g in db.gifts()} == {b.id, c.id}
    assert next(g for g in db.gifts() if g.id == c.id).owner_id is None
    assert foreign_key_problems() == []
    assert "1 unwrapped gift(s) with no owner" in game_problems(db.players(), db.gifts())
    finish_greedily()


def test_removing_a_gifter_also_removes_the_gift_someone_else_holds():
    """Characterization: the holder silently loses the gift. The end-game warning flags it."""
    from whiteelephant.models import game_problems

    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo", "Cy")}
    a, b, c = db.gifts()
    db.unwrap(c.id, edit(c), ids["Ann"])  # Ann holds the gift Cy brought
    db.remove_player(ids["Cy"])  # Cy leaves: their gift tile goes too, even though Ann holds it
    assert {g.id for g in db.gifts()} == {a.id, b.id}
    giftless = [
        m for m in game_problems(db.players(), db.gifts()) if m.startswith("Players without")
    ]
    assert giftless and "Ann" in giftless[0]
    assert foreign_key_problems() == []
    finish_greedily()


def test_removing_a_steal_victim_drops_their_follow_up_turn():
    ids = {n: db.enroll(n, "h") for n in ("Ann", "Bo", "Cy")}
    a, *_ = db.gifts()
    db.unwrap(a.id, edit(a), ids["Ann"])
    db.steal(a.id, edit(a), ids["Bo"])  # Ann is the victim and goes next
    assert pending()[0] == ("Ann", "steal")
    db.remove_player(ids["Ann"])
    assert pending() == [("Cy", "initial")] and foreign_key_problems() == []
    finish_greedily()
