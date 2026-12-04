"""The cloud cap: the runs of a harness that works away are counted against `DEBUSSY_MANAGED_CAP`, never against the machine's cap
(ADR 0115, D10). Through `Sessions`, on a FakeAgent that plays a cloud harness and an in-memory ledger."""

import pytest

from debussy.schema import open_ledger
from debussy.session import FakeAgent, Start, Tell
from debussy.session import Sessions as Brick
from debussy.session.claude import TRAITS as CLAUDE
from debussy.session.runner import Traits

SKY = Traits("sky", "Sky", cloud=True)


def brick(tmp_path, *, cap=4, cloud_cap=1) -> Brick:
    return Brick(open_ledger(":memory:"), FakeAgent(known=[CLAUDE, SKY]), media=tmp_path, cap=cap, managed_cap=cloud_cap)


def tell(b: Brick, name: str, harness: str):
    return b.tell(Tell(name=name, text="x", start=Start(cwd="/w", model="sonnet", harness=harness)))


@pytest.mark.proves("334:C7")
def test_a_second_cloud_run_waits_for_the_cloud_cap_and_is_not_refused(tmp_path):
    b = brick(tmp_path)
    assert tell(b, "a", "sky").outcome != "held"
    held = tell(b, "b", "sky")
    assert held.outcome == "held" and "1 sessions en cours sur 1" in held.why


def test_cloud_runs_do_not_hold_the_local_ones_and_local_runs_do_not_hold_the_cloud(tmp_path):
    b = brick(tmp_path, cap=1)
    tell(b, "local", "claude")
    assert tell(b, "away", "sky").outcome != "held"  # the machine is full, the cloud is not
    assert tell(b, "local2", "claude").outcome == "held"
    assert tell(b, "away2", "sky").outcome == "held"


def test_a_bad_cloud_cap_names_its_own_variable():
    from debussy.kernel.errors import DomainError
    from debussy.session.model import env_cap

    with pytest.raises(DomainError) as e:
        env_cap("abc", "DEBUSSY_MANAGED_CAP")
    assert "DEBUSSY_MANAGED_CAP" in e.value.why and "DEBUSSY_CAP " not in e.value.why
