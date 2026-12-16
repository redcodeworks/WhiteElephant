"""Randomized state-machine tests: random sequences of every operation, valid or not.

Hypothesis generates the sequences; after every step the invariants must hold and nothing
but a ``RuleError`` may escape. ``finish_game`` also checks that the game can always be
completed from whatever state it is in.
"""

import os
import shutil
import tempfile

import pytest
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

from whiteelephant import config, db
from whiteelephant.db import session as db_session
from whiteelephant.models import GiftEdit

# A small pool provokes duplicates, including case and accent variants.
NAMES = st.sampled_from(["Ann", "ann", "Bo", "Cy", "Di", "Éa", "éa", "", "  "])


def edit(g) -> GiftEdit:
    return GiftEdit(gifter_id=g.gifter_id, hint=g.hint, description=f"item-{g.id}")


class GameMachine(RuleBasedStateMachine):
    """Everything the page can do, in random order."""

    def __init__(self):
        super().__init__()
        self._old_path = os.environ.get("DATABASE_PATH")
        self._tmp = tempfile.mkdtemp()
        os.environ["DATABASE_PATH"] = f"{self._tmp}/fuzz.db"
        db.init()

    def teardown(self):
        db_session.engine().dispose()
        shutil.rmtree(self._tmp, ignore_errors=True)
        if self._old_path is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_path

    # ---- helpers ----
    def current(self):
        return next((t for t in db.turns() if t.pending), None)

    def attempt(self, fn, *args):
        try:
            fn(*args)
        except db.RuleError:
            pass  # a refused action is fine; anything else is a bug

    # ---- rules ----
    @rule(name=NAMES, hint=st.text(max_size=12))
    def enroll(self, name, hint):
        self.attempt(db.enroll, name, hint)

    @precondition(lambda self: self.current() is not None)
    @rule(i=st.integers(0, 40), steal=st.booleans())
    def act_as_current_player(self, i, steal):
        gifts = db.gifts()
        pool = [g for g in gifts if g.unwrapped == steal]
        if pool:
            g = pool[i % len(pool)]
            self.attempt(db.steal if steal else db.unwrap, g.id, edit(g), self.current().player_id)

    @precondition(lambda self: self.current() is not None)
    @rule()
    def skip(self):
        self.attempt(db.skip_turn, self.current().id)

    @rule()
    def shuffle(self):
        self.attempt(db.shuffle_pending)

    @precondition(lambda self: bool(db.players()))
    @rule(i=st.integers(0, 40), mode=st.sampled_from(["before", "after", "replace", "bogus"]))
    def insert_turn(self, i, mode):
        players = db.players()
        self.attempt(db.insert_turn, players[i % len(players)].id, mode)

    @precondition(lambda self: any(g.owner_id for g in db.gifts()))
    @rule(i=st.integers(0, 40), give_turn=st.booleans())
    def release_gift(self, i, give_turn):
        holders = [g for g in db.gifts() if g.owner_id]
        self.attempt(db.release_gift, holders[i % len(holders)].owner_id, give_turn)

    @precondition(lambda self: bool(db.gifts()))
    @rule(i=st.integers(0, 40))
    def save_keeping_the_owner(self, i):
        gifts = db.gifts()
        g = gifts[i % len(gifts)]
        self.attempt(
            db.save_gift, g.id, GiftEdit(gifter_id=g.gifter_id, hint="x", owner_id=g.owner_id)
        )

    @precondition(lambda self: bool(db.gifts()) and bool(db.players()))
    @rule(i=st.integers(0, 40), j=st.integers(0, 40))
    def save_with_any_owner(self, i, j):
        """What the details pane's Save does when you pick any owner in the dropdown."""
        gifts, players = db.gifts(), db.players()
        g = gifts[i % len(gifts)]
        owner = players[j % len(players)].id
        self.attempt(db.save_gift, g.id, GiftEdit(gifter_id=g.gifter_id, hint="x", owner_id=owner))

    @precondition(lambda self: bool(db.gifts()) and bool(db.players()))
    @rule(i=st.integers(0, 40), j=st.integers(0, 40), steal=st.booleans())
    def act_out_of_turn(self, i, j, steal):
        """Only the player whose turn it is may unwrap or steal; anyone else must be refused."""
        gifts, players = db.gifts(), db.players()
        cur = self.current()
        others = [p for p in players if cur is None or p.id != cur.player_id]
        if not others:
            return
        g, who = gifts[i % len(gifts)], others[j % len(others)]
        with pytest.raises(db.RuleError):
            (db.steal if steal else db.unwrap)(g.id, edit(g), who.id)

    @precondition(lambda self: bool(db.players()))
    @rule(i=st.integers(0, 40))
    def remove_player(self, i):
        players = db.players()
        self.attempt(db.remove_player, players[i % len(players)].id)

    @rule(on=st.booleans())
    def set_lock(self, on):
        db.set_setting("lock_enabled", "1" if on else "0")

    @rule()
    def start_final_round(self):
        self.attempt(db.start_final_round)

    @rule()
    def end_game(self):
        self.attempt(db.end_game)

    @rule(wipe=st.booleans())
    def reset(self, wipe):
        db.reset_game(wipe)

    @precondition(lambda self: bool(db.players()) and db.phase() != "over")
    @rule()
    def finish_game(self):
        """Liveness: from any state the game can be played to the end without errors."""
        for _ in range(10 * (len(db.players()) + 5)):
            if db.phase() == "over":
                return
            cur = self.current()
            if cur is None:
                if db.phase() == "main":
                    db.start_final_round()
                else:
                    db.end_game()
                continue
            held = any(g.owner_id == cur.player_id for g in db.gifts())
            wrapped = [g for g in db.gifts() if not g.unwrapped]
            if db.phase() == "main" and wrapped and not held:
                db.unwrap(wrapped[0].id, edit(wrapped[0]), cur.player_id)
            else:
                db.skip_turn(cur.id)
        raise AssertionError("game did not finish")

    # ---- invariants ----
    @invariant()
    def at_most_one_gift_per_player(self):
        owners = [g.owner_id for g in db.gifts() if g.owner_id]
        assert len(owners) == len(set(owners)), "a player holds two gifts"

    @invariant()
    def no_dangling_references(self):
        import sqlite3

        with sqlite3.connect(config.database_path()) as c:
            assert c.execute("PRAGMA foreign_key_check").fetchall() == []
            assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

    @invariant()
    def finished_games_have_no_pending_turns(self):
        if db.phase() == "over":
            assert self.current() is None

    @invariant()
    def counters_are_sane(self):
        for g in db.gifts():
            assert g.steals >= 0
            assert not g.final_stolen or g.steals >= 1

    @invariant()
    def wrapped_gifts_have_no_owner(self):
        assert all(g.owner_id is None for g in db.gifts() if not g.unwrapped)

    @invariant()
    def pending_turns_have_distinct_positions(self):
        seqs = [t.seq for t in db.turns() if t.pending]
        assert len(seqs) == len(set(seqs)), f"duplicate positions in the queue: {sorted(seqs)}"


# derandomize: the same sequences every run, so CI is stable (raise max_examples to dig deeper)
FUZZ = settings(
    max_examples=25, stateful_step_count=35, deadline=None, database=None, derandomize=True
)
GameMachine.TestCase.settings = FUZZ

TestGameMachine = GameMachine.TestCase
