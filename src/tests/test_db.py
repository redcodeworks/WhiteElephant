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
