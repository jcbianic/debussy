"""graph: the plan's dependencies as a pure graph over intake numbers. A merged intake stands for the one it was merged into."""

from __future__ import annotations

import pytest

from debussy.plan import graph


@pytest.mark.parametrize(
    ("edges", "merged", "cyclic"),
    [
        ([], {}, False),
        ([(1, 2)], {}, False),
        ([(1, 1)], {}, True),
        ([(1, 2), (2, 1)], {}, True),
        ([(1, 2), (2, 3), (3, 1)], {}, True),
        ([(1, 2), (1, 3), (2, 4), (3, 4)], {}, False),  # a diamond is no cycle
        ([(1, 3), (3, 2)], {}, False),  # A→C→B
        ([(1, 3), (3, 2)], {1: 2}, True),  # …and A merged into B: B waits for C, which waits for B
        ([(1, 3)], {1: 2, 3: 2}, True),  # both ends merged into the same intake
        ([(1, 2)], {2: 3, 3: 4}, False),  # a chain of merges reaches its end
        ([(1, 2), (4, 1)], {2: 3, 3: 4}, True),  # …and the end it reaches may close the loop
    ],
)
def test_a_graph_has_a_cycle_or_not_once_the_merged_stand_for_who_they_joined(edges, merged, cyclic):
    assert graph.cyclic(edges, merged) is cyclic


def test_an_edge_is_read_between_the_survivors_of_its_ends():
    assert graph.standing([(1, 2), (3, 2)], {1: 4, 2: 5}) == {(4, 5), (3, 5)}
