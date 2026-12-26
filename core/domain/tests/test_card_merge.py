"""A pull request merged from the card by the Director (card 471, ADR 0099 amended): the recipe a link cites runs in the bench of the card, the
journal says it began and how it ended as the forge says it, and the handler is woken when the pull request is merged. Through `Cards`; the
recipes are real short commands and GitHub is the world's, which flips when a command touches its marker."""

import threading
import time

import pytest

from conftest import MERGE_OTHER, MERGE_URL, card_to_merge, merge_deposit, merge_pull
from debussy.card import model as d
from debussy.journal import Entry
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.clock import instant
from debussy.kernel.errors import DomainError

HANDLER = Caller("session", "id-0001")


def refused_with(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind.name, e.value.code


def lines(w, c):
    return [x for x in w.cards._journals.of(d.owner(int(c))) if x.kind == "merge"]


def told(w):
    return [m.body for m in w.sessions.get("card-1").messages]


def test_the_command_takes_its_four_variables_even_inside_a_word():
    assert d.merge_argv(("gh", "pr", "merge", "{url}", "--body=#{number} {repository} {card}"), MERGE_URL, 18, "acme/app", 471) == [
        "gh", "pr", "merge", MERGE_URL, "--body=#18 acme/app 471",
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("code", "timed_out", "forge", "outcome"),
    [(0, False, "merged", "merged"), (1, False, "merged", "merged"), (None, True, "merged", "merged"), (None, True, "open", "timeout"),
     (1, False, "open", "failed"), (0, False, "open", "unmerged")],
)  # fmt: skip
def test_the_outcome_is_what_the_forge_says_before_the_code(code, timed_out, forge, outcome):
    assert d.merge_outcome(code, timed_out, forge) == outcome


@pytest.mark.parametrize(
    ("outcome", "code", "text"),
    [("merged", 0, "PR #18 fusionnée par director:jc (code 0)"), ("timeout", None, "délai dépassé"), ("failed", None, "sans code de sortie"),
     ("failed", 3, "non fusionnée, demandée par director:jc : failed (code 3)")],
)  # fmt: skip
def test_the_end_line_tells_the_exit_from_how_it_ended_and_by_whom(outcome, code, text):
    assert text in d.merge_ended(18, outcome, code, "director:jc")


def test_the_recipe_gets_the_normalised_address_of_the_pull_request(world, tmp_path):
    noisy = MERGE_URL + "#frag"
    c, a = card_to_merge(world, tmp_path, "echo {url} > URL; touch MARK", url=noisy)
    world.on_pulls[noisy] = merge_pull()
    world.cards.merges.merge(c, a, DIRECTOR)
    assert (tmp_path / "benches" / "1" / "URL").read_text().strip() == MERGE_URL


@pytest.mark.proves("471:C4")
def test_a_merge_writes_two_lines_by_the_director_and_wakes_the_handler(world, tmp_path):
    c, a = card_to_merge(world, tmp_path, "touch MARK; echo merged ok")
    run = world.cards.merges.merge(c, a, director("jc"))
    begin, end = lines(world, c)
    assert (run.outcome, run.code, run.number, run.state) == ("merged", 0, 18, "merged")
    assert (begin.actor, end.actor) == (director("jc"), director("jc")) and "18" in begin.text and "18" in end.text
    [message] = told(world)[-1:]
    assert "PR #18" in message and "director:jc" in message and f"debussy card show --id {c}" in message


@pytest.mark.proves("471:C5")
def test_a_failed_command_leaves_its_code_and_its_output_and_the_handler_asleep(world, tmp_path):
    c, a = card_to_merge(world, tmp_path, "echo conflict >&2; exit 3")
    before = told(world)
    run = world.cards.merges.merge(c, a, DIRECTOR)
    end = lines(world, c)[-1]
    assert (run.outcome, run.code, run.state) == ("failed", 3, "failed") and "conflict" in run.tail
    assert end.data["outcome"] == "failed" and end.data["code"] == "3" and "conflict" in end.data["tail"]
    assert told(world) == before


def test_a_command_that_failed_but_merged_on_the_forge_is_a_success(world, tmp_path):
    c, a = card_to_merge(world, tmp_path, "touch MARK; exit 1")
    assert world.cards.merges.merge(c, a, DIRECTOR).outcome == "merged"


def test_a_command_that_succeeds_on_a_pull_request_still_open_is_not_merged(world, tmp_path):
    c, a = card_to_merge(world, tmp_path, "exit 0")
    run = world.cards.merges.merge(c, a, DIRECTOR)
    assert (run.outcome, run.state) == ("unmerged", "failed")


@pytest.mark.proves("471:C7")
def test_an_agent_at_work_on_the_card_blocks_the_merge(world, tmp_path):
    c, a = card_to_merge(world, tmp_path)
    world.cards.tell(c, "Reprends.")
    assert refused_with(lambda: world.cards.merges.merge(c, a, DIRECTOR)) == ("REFUSED", "WORKING")
    assert lines(world, c) == []


@pytest.mark.proves("471:C8")
def test_a_session_is_refused_and_so_is_a_pull_request_that_is_no_deposit_of_the_board_or_already_merged(world, tmp_path):
    c, a = card_to_merge(world, tmp_path)
    assert refused_with(lambda: world.cards.merges.merge(c, a, HANDLER)) == ("REFUSED", "DIRECTOR_ONLY")
    elsewhere = merge_deposit(world, c, "pr", MERGE_OTHER)
    assert refused_with(lambda: world.cards.merges.merge(c, elsewhere, DIRECTOR))[1] == "PR"
    assert refused_with(lambda: world.cards.merges.merge(c, 999, DIRECTOR))[1] == "PR"
    marker = tmp_path / "benches" / "1"
    marker.mkdir(parents=True, exist_ok=True)
    (marker / "merged").write_text("")
    assert refused_with(lambda: world.cards.merges.merge(c, a, DIRECTOR)) == ("REFUSED", "MERGED")


@pytest.mark.proves("471:C8")
def test_a_type_that_cites_no_recipe_is_refused(world, tmp_path):
    c, a = card_to_merge(world, tmp_path, type="plain")
    assert refused_with(lambda: world.cards.merges.merge(c, a, DIRECTOR)) == ("REFUSED", "RECIPE")


@pytest.mark.proves("471:C8")
def test_a_closed_pull_request_is_refused(world, tmp_path):
    c, a = card_to_merge(world, tmp_path)
    world.on_pulls[MERGE_URL] = merge_pull(state="closed")
    assert refused_with(lambda: world.cards.merges.merge(c, a, DIRECTOR)) == ("REFUSED", "CLOSED")


@pytest.mark.slow
@pytest.mark.proves("471:C6")
def test_a_command_past_its_delay_is_ended_and_the_pull_request_read_again(world, tmp_path, monkeypatch):
    c, a = card_to_merge(world, tmp_path, "sleep 5")
    monkeypatch.setattr(d, "MERGE_WITHIN", 0.05)
    run = world.cards.merges.merge(c, a, DIRECTOR)
    assert (run.outcome, run.state) == ("timeout", "failed") and lines(world, c)[-1].data["outcome"] == "timeout"


@pytest.mark.proves("471:C9")
def test_while_it_runs_the_state_is_running_and_a_second_launch_is_refused(world, tmp_path, monkeypatch):
    c, a = card_to_merge(world, tmp_path, "until [ -e GO ]; do sleep 0.02; done")
    monkeypatch.setattr(d, "MERGE_WITHIN", 5)  # a second one let through would wait for GO as well
    done = []
    t = threading.Thread(target=lambda: done.append(world.cards.merges.merge(c, a, DIRECTOR)))
    t.start()
    try:
        deadline = time.monotonic() + 5
        while len(lines(world, c)) < 1 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert d.merge_state(world.cards._journals.of(d.owner(int(c))), a, instant(world.cards._clock()).timestamp()) == "running"
        assert refused_with(lambda: world.cards.merges.merge(c, a, DIRECTOR)) == ("REFUSED", "MERGING")
    finally:
        (tmp_path / "benches" / "1" / "GO").touch()
        t.join()
    assert done and len(lines(world, c)) == 2


def test_a_beginning_with_no_end_is_interrupted_past_the_delay_and_no_longer_blocks(world, tmp_path):
    c, a = card_to_merge(world, tmp_path)
    entries = world.cards._journals.of(d.owner(int(c)))
    begin = Entry(d.owner(int(c)), "2026-01-01T00:00:00Z", DIRECTOR, "merge", "début", data={"phase": "begin", "artifact": str(a)})
    soon = instant("2026-01-01T00:00:00Z").timestamp()
    assert d.merge_state([*entries, begin], a, soon + 10) == "running"
    assert d.merge_state([*entries, begin], a, soon + d.MERGE_WITHIN + 61) == "interrupted"


def merge_of(world, c):
    [source] = world.cards.diffs.diff(c).sources
    return source


@pytest.mark.proves("471:C1")
def test_the_diff_offers_the_merge_of_an_open_pull_request_whose_type_cites_a_recipe(world, tmp_path):
    c, a = card_to_merge(world, tmp_path, "echo hi")
    source = merge_of(world, c)
    m = source.merge
    assert source.artifact == a
    assert (m.artifact, m.number, m.title, m.base, m.state, m.blocked) == (a, 18, "Reprendre le tableau", "main", "ready", "")
    assert m.command == ["sh", "-c", "echo hi"] and m.recipe == "fusion"


@pytest.mark.proves("471:C1")
def test_the_links_of_the_card_carry_the_same_merge_as_the_diff(world, tmp_path):
    c, a = card_to_merge(world, tmp_path, "echo hi")
    [link] = [x for x in world.cards.diffs.links(c).links if x.id == a]
    assert link.merge == merge_of(world, c).merge and link.merge.number == 18


@pytest.mark.proves("471:C5")
def test_an_address_deposited_twice_tells_the_same_merge_on_its_older_line(world, tmp_path):
    c, old = card_to_merge(world, tmp_path, "echo conflict >&2; exit 3")
    new = merge_deposit(world, c, "pr", MERGE_URL)  # the same pull request, deposited again: the act writes under this last deposit
    world.cards.merges.merge(c, old, director("jc"))
    by_id = {x.id: x.merge for x in world.cards.diffs.links(c).links}
    assert (by_id[old].state, by_id[old].code) == (by_id[new].state, by_id[new].code) == ("failed", 3)


@pytest.mark.proves("471:C1")
def test_a_link_has_no_merge_without_a_recipe(world, tmp_path):
    c, a = card_to_merge(world, tmp_path, type="plain")
    assert [x.merge for x in world.cards.diffs.links(c).links if x.id == a] == [None]


@pytest.mark.proves("471:C1")
def test_a_link_has_no_merge_once_the_pull_request_is_closed(world, tmp_path):
    c, a = card_to_merge(world, tmp_path)
    world.on_pulls[MERGE_URL] = merge_pull(state="closed")
    assert [x.merge for x in world.cards.diffs.links(c).links if x.id == a] == [None]


@pytest.mark.proves("471:C1")
def test_no_merge_without_a_recipe(world, tmp_path):
    c, _ = card_to_merge(world, tmp_path, type="plain")
    assert merge_of(world, c).merge is None


@pytest.mark.proves("471:C1")
def test_no_merge_once_the_pull_request_is_closed(world, tmp_path):
    c, _ = card_to_merge(world, tmp_path)
    world.on_pulls[MERGE_URL] = merge_pull(state="closed")
    assert merge_of(world, c).merge is None


@pytest.mark.proves("471:C7")
def test_the_merge_is_dimmed_while_an_agent_works_on_the_card(world, tmp_path):
    c, _ = card_to_merge(world, tmp_path)
    world.cards.tell(c, "Reprends.")
    assert merge_of(world, c).merge.blocked == "WORKING"


@pytest.mark.proves("471:C5")
def test_a_failed_attempt_is_read_back_with_its_code_its_output_and_its_author(world, tmp_path):
    c, a = card_to_merge(world, tmp_path, "echo conflict >&2; exit 3")
    world.cards.merges.merge(c, a, director("jc"))
    m = merge_of(world, c).merge
    assert (m.state, m.outcome, m.code, m.by) == ("failed", "failed", 3, "director:jc") and "conflict" in m.tail and m.at


@pytest.mark.proves("471:C4")
def test_an_end_merged_in_the_journal_beats_a_forge_cache_that_still_says_open(world, tmp_path):
    c, a = card_to_merge(world, tmp_path, "touch MARK")
    world.cards.merges.merge(c, a, DIRECTOR)
    (tmp_path / "benches" / "1" / "merged").unlink()  # the forge's cache says open again
    assert merge_of(world, c).merge is None


@pytest.mark.proves("471:C9")
def test_a_beginning_with_no_end_is_read_as_running(world, tmp_path):
    c, a = card_to_merge(world, tmp_path)
    with world.cards._lock, world.cards._store.transaction():
        world.cards._journals.write(
            Entry(d.owner(int(c)), world.cards._clock(), DIRECTOR, "merge", "début", data={"phase": "begin", "artifact": str(a)})
        )
    assert merge_of(world, c).merge.state == "running"
