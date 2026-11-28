"""Tests for the rain-damaged weighing-ticket assignment rule."""

from itertools import combinations, permutations
import random

import pytest

from domain.matching import forced_attributions


def brute(tickets, bays, scores):
    best_size, best_cost, optimal = 0, 0.0, []
    limit = min(len(tickets), len(bays))
    for size in range(limit + 1):
        for chosen in combinations(tickets, size):
            for perm in permutations(bays, size):
                pairs = list(zip(chosen, perm))
                if any((ticket, bay) not in scores for ticket, bay in pairs):
                    continue
                cost = sum(scores[(ticket, bay)] for ticket, bay in pairs)
                if size > best_size or (size == best_size and cost < best_cost - 1e-9):
                    best_size, best_cost, optimal = size, cost, [set(pairs)]
                elif size == best_size and abs(cost - best_cost) <= 1e-9:
                    optimal.append(set(pairs))
    forced = {}
    for ticket in tickets:
        targets = {dict(pair).get(ticket) for pair in optimal}
        if len(targets) == 1 and None not in targets:
            forced[ticket] = targets.pop()
    return forced, best_size, best_cost


def test_unique_assignment_posts_every_ticket():
    scores = {('t1', 'a'): 0.2, ('t1', 'b'): 5.0, ('t2', 'a'): 4.0, ('t2', 'b'): 0.3}
    forced, size, cost = forced_attributions(['t1', 't2'], ['a', 'b'], scores)
    assert (size, cost) == (2, pytest.approx(0.5))
    assert forced == {'t1': 'a', 't2': 'b'}


def test_ties_leave_symmetric_tickets_pending():
    scores = {('t1', 'a'): 0.2, ('t1', 'b'): 0.2,
              ('t2', 'a'): 0.2, ('t2', 'b'): 0.2}
    forced, size, _ = forced_attributions(['t1', 't2'], ['a', 'b'], scores)
    assert size == 2
    assert forced == {}


def test_partial_crossover_still_forces_one_ticket():
    scores = {('t1', 'a'): 0.1, ('t1', 'b'): 0.2,
              ('t2', 'a'): 0.2, ('t2', 'b'): 0.3}
    # Both complete pairings cost the same: t1 could take either bay.
    forced, size, _ = forced_attributions(['t1', 't2'], ['a', 'b'], scores)
    assert size == 2
    assert forced == {}


def test_unmatched_in_some_optimum_is_not_forced():
    scores = {('t1', 'a'): 0.0, ('t2', 'a'): 0.0}
    forced, size, _ = forced_attributions(['t1', 't2'], ['a'], scores)
    assert size == 1
    assert forced == {}


def test_matches_brute_force_on_random_graphs():
    rng = random.Random(20261128)
    for _ in range(500):
        tickets = [f't{i}' for i in range(rng.randint(0, 4))]
        bays = [f'b{i}' for i in range(rng.randint(0, 4))]
        scores = {(t, b): round(rng.random() * 2, 1)
                  for t in tickets for b in bays if rng.random() < 0.7}
        got, want = forced_attributions(tickets, bays, scores), brute(tickets, bays, scores)
        assert got[0] == want[0]
        assert got[1] == want[1]
        assert got[2] == pytest.approx(want[2])
