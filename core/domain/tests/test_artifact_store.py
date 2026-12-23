"""The module Artefact's table, through its interface (ADR 0060): a row per deposit, known by an opaque owner and its place, written in
the transaction its owner holds open, read back as it was written. The owners are made up (`ticket:12`)."""

from dataclasses import fields
from pathlib import Path

import pytest

from debussy.artifact import Artifacts
from debussy.artifact.model import (
    Anchor,
    Context,
    Criterion,
    Deposit,
    Finding,
    Node,
    Plan,
    Proof,
    Proposal,
    Question,
    Shot,
    Step,
    Ticket,
)
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.schema import open_ledger

AT = "2026-11-13T10:00:00Z"
MEDIA = Path("unused")  # the table alone: no file is kept here


@pytest.fixture
def ledger():
    return open_ledger(":memory:")


def written(ledger, owner, place, deposit, actor=DIRECTOR, name="x"):
    with ledger.lock, ledger.transaction():
        return Artifacts(ledger, media=MEDIA).add(owner, place, AT, actor, name, deposit)


def test_a_row_is_read_back_as_it_was_written_by_its_owner_and_place(ledger):
    asked = Question("mobile", "Garder ?", (("keep", "Garder"), ("drop", "Retirer")), recommend="keep", after=("a", "x"))
    shot = Shot("home", "L'accueil", "after", "theme=dark", "rien ne bouge", "main")
    plan = Plan((("theme", ("dark", "light")),), (Proof("home", "L'accueil", "rien", ("theme=dark",)),))
    deposits = {
        3: Deposit("questions", "q.toml", (asked,), set="t1", interactive=True),
        5: Deposit("screens", "a.png", set="t2", shot=shot, plan=plan, commit="abc123", commit_at=AT),
        8: Deposit("pr", "", url="https://example.org/pull/1", set="t3"),
    }
    for place, d in deposits.items():
        written(ledger, "ticket:12", place, d, Caller("engine", "sweep"), f"n{place}")
    written(ledger, "ticket:13", 4, Deposit("other", "o.txt"))
    found = Artifacts(ledger, media=MEDIA).of("ticket:12")
    assert list(found) == [3, 5, 8]
    assert {p: a.deposit for p, a in found.items()} == deposits
    assert [(a.at, a.actor, a.name, a.pruned) for a in found.values()] == [(AT, Caller("engine", "sweep"), f"n{p}", 0) for p in (3, 5, 8)]
    assert list(Artifacts(ledger, media=MEDIA).of("ticket:13")) == [4] and Artifacts(ledger, media=MEDIA).of("ticket:14") == {}


def test_every_field_of_a_deposit_is_read_back_as_it_was_written(ledger):
    asked = Question(
        "mobile", "Garder ?", (("keep", "Garder"), ("drop", "Retirer")), "le contexte", "keep", "la raison", background="le fond"
    )
    whole = Deposit(
        "all",
        "a.md",
        questions=(asked,),
        set="t1",
        url="https://example.org",
        plan=Plan((("theme", ("dark", "light")),), (Proof("home", "L'accueil", "rien", ("theme=dark",)),)),
        shot=Shot("home", "L'accueil", "after", "theme=dark", "rien ne bouge", "main"),
        interactive=True,
        commit="abc123",
        commit_at=AT,
        nodes=(Node("a", "A"), Node("b", "B", ("a",), "le contexte", (asked,), True)),
        dropped=("c",),
        path="/accueil",
        proposals=(Proposal("P1", 3, "une page"),),
        criteria=(Criterion("C1", 5, ("test", "capture"), "elle s'ouvre"),),
        findings=(Finding("R1", 7, ("C1",), "elle ne s'ouvre pas"),),
        preamble="avant tout",
        steps=(
            Step("Un", 9, "la raison", "attention", (Anchor("a.py", "new", 1, 2, "x", "ici"),), (Context("python", "a.py", 1, 2, "x"),)),
        ),
        tickets=(Ticket("t1", ("C1",), ("page",), ("+a→b",), ("+page:Page",)),),
    )
    bare = {f.name for f in fields(Deposit) if getattr(whole, f.name) == f.default}
    assert not bare, "a field of the deposit that this test does not write"
    written(ledger, "ticket:12", 3, whole)
    written(ledger, "ticket:13", 4, whole)
    found = Artifacts(ledger, media=MEDIA).of_each(["ticket:12", "ticket:13"])
    assert found["ticket:12"][3].deposit == whole == found["ticket:13"][4].deposit


def test_a_row_is_written_only_in_its_owners_transaction(ledger):
    with pytest.raises(RuntimeError, match="transaction"):
        Artifacts(ledger, media=MEDIA).add("ticket:12", 1, AT, DIRECTOR, "x", Deposit("t", "f"))
    assert Artifacts(ledger, media=MEDIA).of("ticket:12") == {}


def test_a_failed_transaction_leaves_no_row(ledger):
    with pytest.raises(ZeroDivisionError), ledger.lock, ledger.transaction():
        Artifacts(ledger, media=MEDIA).add("ticket:12", 1, AT, DIRECTOR, "x", Deposit("t", "f"))
        _ = 1 / 0
    assert Artifacts(ledger, media=MEDIA).of("ticket:12") == {}


@pytest.mark.parametrize("owner", ["12", "ticket", ":12", "Ticket:12", "ticket:"])
def test_an_owner_is_a_kind_and_a_ref(ledger, owner):
    with pytest.raises(ValueError, match="kind"):
        written(ledger, owner, 1, Deposit("t", "f"))


def test_one_place_holds_one_artifact(ledger):
    written(ledger, "ticket:12", 1, Deposit("t", "f"))
    with pytest.raises(Exception, match="UNIQUE"):
        written(ledger, "ticket:12", 1, Deposit("t", "g"))


def test_the_rows_of_an_owner_that_goes_go_with_it_and_no_other(ledger):
    written(ledger, "ticket:12", 3, Deposit("a", "a.txt"))
    written(ledger, "ticket:12", 5, Deposit("pr", "", url="https://example.org/pull/1"))
    written(ledger, "ticket:13", 4, Deposit("other", "o.txt"))
    with pytest.raises(RuntimeError, match="transaction"):
        Artifacts(ledger, media=MEDIA).purge(["ticket:12"])
    with ledger.lock, ledger.transaction():
        assert Artifacts(ledger, media=MEDIA).purge(["ticket:12", "ticket:14"]) == 2
    assert Artifacts(ledger, media=MEDIA).of("ticket:12") == {} and list(Artifacts(ledger, media=MEDIA).of("ticket:13")) == [4]
