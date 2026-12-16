"""Game rules, tested on the models alone (no database)."""

import pytest

from whiteelephant.errors import RuleError
from whiteelephant.models import (
    Gift,
    GiftEdit,
    InsertMode,
    Phase,
    StealBlock,
    Turn,
    TurnKind,
    TurnQueue,
)


def turns(*players: int) -> list[Turn]:
    return TurnQueue.fresh(players)


def order(queue: TurnQueue) -> list[tuple[int, str]]:
    return [(t.player_id, t.kind) for t in queue.pending]


# ---- Gift ----
def test_steal_moves_gift_and_reports_victim():
    gift = Gift(id=1, owner_id=1, unwrapped=True)
    victim = gift.steal_by(2, GiftEdit(), Phase.MAIN, True, None)
    assert (victim, gift.owner_id, gift.prev_owner_id, gift.steals) == (1, 2, 1, 1)


def test_lock_after_max_steals_only_in_main_phase():
    gift = Gift(id=1, owner_id=1, steals=3)
    assert gift.steal_blocker(Phase.MAIN, True) is StealBlock.LOCKED
    assert gift.steal_blocker(Phase.MAIN, False) is None
    assert gift.steal_blocker(Phase.FINAL, True) is None
    assert gift.steal_blocker(Phase.OVER, False) is StealBlock.OVER


def test_no_stealing_back_or_from_yourself():
    gift = Gift(id=1, owner_id=2, prev_owner_id=1)
    with pytest.raises(RuleError, match="stealing back"):
        gift.check_stealable(Phase.MAIN, True, 1)
    with pytest.raises(RuleError, match="already owns"):
        gift.check_stealable(Phase.MAIN, True, 2)


def test_holding_a_gift_blocks_steal_except_in_final_round_swap():
    mine = Gift(id=2, owner_id=3)
    with pytest.raises(RuleError, match="already holds"):
        Gift(id=1, owner_id=1).steal_by(3, GiftEdit(), Phase.MAIN, True, mine)
    gift = Gift(id=1, owner_id=1)
    gift.steal_by(3, GiftEdit(), Phase.FINAL, True, mine)
    assert (mine.owner_id, gift.owner_id, gift.final_stolen) == (1, 3, True)
    assert gift.steal_blocker(Phase.FINAL, True) is StealBlock.FINAL_STOLEN


def test_ownerless_gift_steal_is_a_pickup():
    gift = Gift(id=1, owner_id=None, steals=2)
    assert gift.steal_by(2, GiftEdit(), Phase.MAIN, True, None) is None
    assert (gift.owner_id, gift.steals) == (2, 2)


def test_unwrap_and_release():
    gift = Gift(id=1)
    gift.unwrap_by(4, GiftEdit(description="Mug"), None)
    assert (gift.unwrapped, gift.owner_id, gift.description) == (True, 4, "Mug")
    gift.release()
    assert gift.owner_id is None and gift.unwrapped
    with pytest.raises(RuleError):
        gift.release()
    with pytest.raises(RuleError):
        Gift(id=2).unwrap_by(None, GiftEdit(), None)


# ---- TurnQueue ----
def test_complete_for_prefers_the_acting_players_turn():
    queue = TurnQueue(turns(1, 2, 3))
    queue.complete_for(2)
    assert order(queue) == [(1, "initial"), (3, "initial")]
    queue.complete_for(99)  # unknown player: falls back to the current turn
    assert order(queue) == [(3, "initial")]


def test_push_front_puts_victim_next():
    queue = TurnQueue(turns(1, 2, 3))
    queue.complete_for(1)
    queue.push_front(1, TurnKind.STEAL)
    assert order(queue) == [(1, "steal"), (2, "initial"), (3, "initial")]


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        (InsertMode.BEFORE, [9, 1, 2]),
        (InsertMode.AFTER, [1, 9, 2]),
    ],
)
def test_insert_modes(mode, expected):
    queue = TurnQueue(turns(1, 2))
    new = queue.insert(9, mode)
    assert [t.player_id for t in queue.pending] == expected  # no existing turn is ever removed
    assert new in queue.pending


def test_insert_into_empty_queue():
    queue = TurnQueue([])
    queue.insert(5, InsertMode.AFTER)
    assert order(queue) == [(5, "manual")]


def test_shuffle_keeps_positions_and_players():
    queue = TurnQueue(turns(*range(1, 9)))
    queue.shuffle()
    assert sorted(t.player_id for t in queue.pending) == list(range(1, 9))
    assert sorted(t.seq for t in queue.pending) == list(range(1, 9))


def test_final_round_is_reverse_of_original_order_and_needs_all_turns_done():
    queue = TurnQueue(turns(1, 2, 3))
    with pytest.raises(RuleError, match="pending"):
        queue.final_round()
    queue.finish()
    final = queue.final_round()
    assert [t.player_id for t in final] == [3, 2, 1]
    assert {t.kind for t in final} == {TurnKind.FINAL}
    with pytest.raises(RuleError, match="No players"):
        TurnQueue([]).final_round()


def test_append_goes_last():
    queue = TurnQueue(turns(1, 2))
    queue.append(3)
    assert [t.player_id for t in queue.pending] == [1, 2, 3]


# ---- game_problems ----
def test_game_problems_flags_missing_gifts_and_leftovers():
    from whiteelephant.models import Player, game_problems

    players = [Player(id=1, name="Ann"), Player(id=2, name="Bo"), Player(id=3, name="Cy")]
    ok = [Gift(id=i, owner_id=i, unwrapped=True) for i in (1, 2, 3)]
    assert game_problems(players, ok) == []

    broken = [
        Gift(id=1, owner_id=None, unwrapped=True),  # released
        Gift(id=2, owner_id=2, unwrapped=True),
        Gift(id=3, owner_id=None, unwrapped=False),  # still wrapped
    ]
    problems = game_problems(players, broken)
    assert problems == [
        "Players without a gift: Ann, Cy",
        "1 gift(s) still wrapped",
        "1 unwrapped gift(s) with no owner",
    ]
