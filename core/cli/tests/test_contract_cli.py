"""One contract case per verb of the CLI: its words and options reach the verb of the brick (the output says it) and the refusal comes back with the
brick's own code. What a brick does is the brick's tests' (`domain/tests/`); this file proves the CLI is wired to it, and `test_every_verb_has_a_contract_case`
that no verb escapes it."""

import pytest

from debussy_cli.instance_agents import commands

# (the words, filled from FILL; the exit code; a fragment of the output). A refusal (exit > 0) names the brick's code, so a verb the router never reached cannot pass for one.
CARD = [
    ("card create --title X --board {board}", 0, "created 2 « X »"),
    ("card request hello", 3, "NO_SELF_BOARD"),
    ("card issues --board {board} --group g", 2, "GROUP"),
    ("card pulls --board {board} --group g", 2, "GROUP"),
    ("card arm --board {board} --group g --issue 1", 2, "GROUP"),
    ("card show --id {card}", 0, "board idea"),
    ("card timeline --id {card}", 0, "card 1  live"),
    ("card cost --id {card}", 0, "by who worked"),
    ("card relations --id {card}", 0, "root card-handler"),
    ("card instruments --id {card}", 0, "card 1  card-1"),
    ("card list", 0, "-- 1 of 1 card(s)"),
    ("card awaiting", 0, "0 card(s) await the Director"),
    ("card stats --board {board}", 0, "1 und"),
    ("card stats", 2, "BOARD"),  # the edge's own refusal: no --board
    ("card trend", 2, "BOARD"),
    ("card waiting", 2, "BOARD"),
    ("card clone --board {board}", 0, "clone of product"),
    ("card trend --board {board}", 0, "0 point(s) on idea"),
    ("card waiting --board {board}", 0, "0 card(s) wait on idea"),
    ("card state --id {card} --to done", 0, "state 1 done"),
    ("card type --id {card} --to idea", 0, "type 1 idea"),
    ("card theme --id {card} --to blue", 0, "theme 1 blue"),
    ("card lot --id {card} --to 9.9.9", 2, "LOT"),
    ("card rename --id {card} --title New", 0, "renamed 1 « New »"),
    ("card split --id {card} --title S --brief b", 2, "SPLIT_COUNT"),
    ("card archive --id {card} --reason r", 0, "archived 1"),
    ("card pause --id {card} --reason r", 0, "paused 1"),
    ("card follow --id {card} --on {card}", 2, "SELF_FOLLOW"),  # a card follows another: the one card of the world is not another
    ("card relieve --id {card} --reason r", 3, "WORKING"),
    ("card merge --id {card} --pull 99", 3, "PR"),  # a pull request no deposit of the card names
    ("card publish --id {card} --pull 99", 3, "PR"),
    ("card resume --id {card}", 0, "resumed 1"),
    ("card recap --id {card}", 2, "RECAP"),
    ("card recap --id {card} --show", 1, "RECAP"),
    ("card prune --id {card}", 3, "NOT_FINISHED"),
    ("card unarchive --id {card} --reason r", 0, "unarchived 1"),
    ("card artifact --id {card} --type x --url http://a/b", 2, "ARTIFACT"),
    ("card links --id {card}", 0, "no link"),
    ("card decide --id {card} --seen 1 --decision d --option o", 3, "STALE"),
    ("card demand --id {card} --for x", 2, "ASK"),
    ("card write --id {card} --kind k hi", 2, "KIND"),
    ("card answer --id {card} --artifact 1 --question q --option o", 1, "QUESTIONNAIRE"),
    ("card review --id {card} --path a --line 1 hi", 2, "DIFF_FILE"),
    ("card comment --id {card} --artifact 1 --line 1 hi", 1, "ARTIFACT"),
    ("card tell --id {card} hi", 0, "queued card-1"),
    ("card talk --id {card} --with ravel hi", 1, "UNKNOWN"),
    ("card relaunch --id {card}", 0, "queued card-1"),
    ("card progress --id {card} hi", 0, "progress 1: hi"),
    ("card branch --id {card} --repository r --head h", 2, "REPOSITORY"),
]
AGENT = [
    ("assignment list", 0, "1 of 1 assignment(s)"),
    ("assignment show --name nobody", 1, "UNKNOWN"),
    ("agent list", 0, "card-handler"),
    ("agent create --name Farrenc", 0, "created"),
    ("agent merge --id {agent} --into {agent} --yes", 2, "SAME"),
    ("agent edit --id ghost --add-hook h", 1, "NO_FILE"),
    ("agent personas", 0, "no persona"),
    ("agent connectors", 0, "Connectors:"),
    ("agent show --name nobody", 1, "UNKNOWN"),
    ("agent assignments --id nobody", 1, "UNKNOWN"),
    ("agent delegate --to ravel x", 3, "NOT_A_SESSION"),
    ("agent costs --id nobody", 1, "UNKNOWN"),
    ("agent documents --id nobody", 0, "keeps no document"),
    ("agent talk --id nobody x", 1, "UNKNOWN"),
    ("agent learn --name nobody", 3, "NO_SELF_BOARD"),
    ("agent skill list", 0, "no skill"),
    ("agent skill show --skill ghost", 1, "NO_SKILL"),
    ("agent skill usage --id nobody", 0, "none called"),
    ("skills pull --skill ghost", 1, "NO_SKILL"),
    ("skills plugin --source acme/ghost --folder .", 1, "NO_SOURCE"),
    ("skills upgrade --skill ghost", 3, "NOT_PULLED"),
    ("skills own --skill ghost", 3, "NOT_PULLED"),
    ("skills unlock --skill ghost", 1, "NO_SKILL"),
    ("skills write --skill s", 0, "written"),
    ("skills drop --skill ghost", 1, "NO_SKILL"),
    ("library source add --source nope", 2, "BAD_SOURCE"),
    ("library source list", 0, "no library"),
    ("library source remove --source ghost", 1, "NO_SOURCE"),
    ("library source update", 0, "no library"),
]
BOARD = [
    ("board create --name Flux --brief b", 0, "« Flux »: started steward-"),
    ("board check --file /dev/null", 2, "DEFINITION"),
    ("board edit --id {board} --file /dev/null", 2, "DEFINITION"),
    ("board show --id {board}", 0, "idea  « Produit »"),
    ("board file --id {board}", 0, "idea.toml"),
    ("board list", 0, "idea"),
    ("board recruit --id {board}", 0, "reviewer"),
    ("board dismiss --id {board} --agent ghost", 1, "RECRUIT"),
    ("board set --id {board}", 2, "NOTHING"),
    ("board type --id {board} --type Two_Words", 2, "STATE"),
    ("board tell --id {board} hi", 0, "started steward-idea"),
    ("board talk --id {board} --agent ghost hi", 3, "NOT_RECRUIT"),
    ("board note --id {board} x", 3, "NOT_AN_ACT"),
    ("board incident --id {board} x", 3, "NOT_AN_ACT"),
    ("board designate --id {board} --path rel", 2, "PATH"),
    ("board capacity --id {board}", 0, "capacity idea: no limit"),
    ("board preset --id {board}", 0, "idea: no preset"),
    ("board queue-share --id {board}", 0, "queue share idea: none"),
    ("board delete --id {board}", 2, "YES"),
    ("board stewards --id {board}", 0, "idea: no steward"),
    ("board routines --id {board}", 0, "idea: no routine"),
    ("board group --id {board} --group x --state opened", 2, "STATE"),
    ("board ungroup --id {board} --group x", 1, "GROUP"),
    ("board lot --id {board} --name x --landed --open", 2, "STATE"),
    ("board unlot --id {board} --name x", 1, "LOT"),
    ("board sync", 0, "registered"),
    ("board routine run --id {board} --routine ghost", 1, "ROUTINE"),
    ("board routine on --id {board} --routine ghost", 1, "ROUTINE"),
    ("board routine off --id {board} --routine ghost", 1, "ROUTINE"),
    ("board steward on --id {board} --post ghost", 1, "STEWARD"),
    ("board steward off --id {board} --post ghost", 1, "STEWARD"),
    ("board steward relieve --id {board} --post ghost --reason r", 1, "STEWARD"),
]
SESSION = [
    ("session tell --name card-1 hi", 0, "queued card-1 run 1"),
    ("session show --name card-1", 0, "card-1  starting"),
    ("session show --name nobody", 1, "NOT_FOUND"),
    ("session trace --name card-1", 0, "cwd "),
    ("session transcript --name card-1", 0, "=== run 1"),
    ("session trail --name card-1", 0, "director tell ok"),
    ("session list", 0, "card-1  "),
    ("session ceilings", 0, "cap 4 (default)"),
    ("session costs", 2, "NO_OWNER"),
    ("session costs --owner assignment:1", 0, "$"),
    ("session tree --name card-1", 0, "-- 1 session, 1 run"),
    ("session annotate --name card-1 --title T", 0, "annotated card-1 « T »"),
    ("session stop --name card-1 --reason r", 0, "stopped card-1"),
    ("session archive --name card-1 --reason r", 0, "archived card-1"),
    ("session sweep", 0, "settled 0, delivered 0"),
    ("whoami", 2, "NO_SESSION"),
]
PLAN = [
    ("plan idea --title X", 0, "idea 1 « X »"),
    ("plan triage --id 1 --to raw", 1, "NOT_FOUND"),
    ("plan drop --id 1 --reason r", 1, "NOT_FOUND"),
    ("plan merge --id 1 --into 2", 1, "NOT_FOUND"),
    ("plan address --id 1", 1, "NOT_FOUND"),
    ("plan show", 0, "to triage (0)"),
    ("plan issues", 0, "issues (0)"),
    ("plan take --board {board} --number 1", 2, "GROUP"),
    ("plan arm --id 1", 1, "NOT_FOUND"),
    ("plan talk --agent ghost hi", 3, "NOT_RECRUIT"),
    ("plan block --id 1", 1, "NOT_FOUND"),
    ("plan place --id 1 --horizon h", 1, "NOT_FOUND"),
    ("plan attach --id 1 --feature 1", 1, "NOT_FOUND"),
    ("plan feature add --title F", 0, "feature 1 « F »"),
    ("plan release add --name R", 0, "release 1 « R »"),
    ("plan release attach --feature 1 --release 1", 1, "NOT_FOUND"),
    ("plan release deliver --id 1", 1, "NOT_FOUND"),
]
INSTANCE_STATE = [
    ("host show", 0, "machine ok"),
    ("host history", 0, "24h: no sample yet"),
    ("journal", 2, "SCOPE"),
    ("journal --scope *", 0, ""),
    ("account show", 0, "logged in "),
    ("account check", 0, "\nok\n"),
    ("account login", 2, "NO_TERMINAL"),
    ("account logout", 3, "RUNNING"),
    ("account expect --none", 0, "logged in "),
    ("account quota", 0, "quota "),
    ("account pace", 0, "pacing burn seven_day"),
    ("account quota-history", 0, "24h: no reading kept yet"),
    ("runner join http://x", 2, "FINGERPRINT"),
    ("runner serve --once", 1, "RUNNER"),
    ("runner list", 0, "hub  "),
    ("director invite ana", 3, "NOT_A_TERMINAL"),
    ("director revoke ghost", 3, "NOT_A_TERMINAL"),
    ("director list", 0, "no login yet"),
    ("director avatar --login ghost --clear", 1, "LOGIN"),
    ("timing top", 0, "KIND"),
    ("timing compare --before 2026-01-01..2026-01-02 --after 2026-01-02..2026-01-03", 0, "better if mean ratio"),
]
INSTANCE = [
    ("instance show", 0, "instance - (none"),
    ("instance curtain", 0, "no curtain"),
    ("instance init --name X", 2, "IN_CHECKOUT"),  # the checkout holds no instance: refused before any write
    ("instance rename Foo", 1, "NO_INSTANCE"),
    ("instance reload", 0, "boards: registered"),
    ("instance align", 1, "NO_INSTANCE"),
    ("instance publish", 3, "NO_DRAFT"),
    ("instance setup", 1, "NO_INSTANCE"),
    ("instance orphans", 0, "no orphan reference"),
    ("instance restart", 1, "RESTART"),
    ("instance agents list", 0, "archivist"),
    ("instance agents pull --template ghost", 1, "NO_TEMPLATE"),
    ("instance agents diff --template ghost", 1, "NO_TEMPLATE"),
    ("instance agents check", 0, "all exist"),
    ("instance avatars list", 0, "no avatar"),
    ("instance avatars pull --avatar ghost.png", 1, "NO_AVATAR"),
    ("instance avatars show --avatar ghost.png", 1, "NO_AVATAR"),
    ("instance avatars upgrade --avatar ghost.png", 1, "NO_AVATAR"),
    ("instance avatars keep --avatar ghost.png", 1, "NO_AVATAR"),
    ("instance personas list", 0, "no persona"),
    ("instance personas pull --persona ghost", 1, "NO_PERSONA"),
    ("instance personas upgrade --persona ghost", 1, "NO_PERSONA"),
    ("instance personas keep --persona ghost", 1, "NO_PERSONA"),
]
CASES = CARD + AGENT + BOARD + SESSION + PLAN + INSTANCE_STATE + INSTANCE

FILL = {"card": "1", "board": "idea", "agent": "ravel"}

# a verb of no brick, and the test that proves it where it is: the stack, the checkout, the installed update, the runs of the queue
PROVED_ELSEWHERE = {
    "start": "test_stack.py",
    "stop": "test_stack.py",
    "init": "test_checkout.py",
    "test": "test_checkout.py",
    "update": "test_update_installed.py",
    "run": "test_run_cli.py",
    "help": "test_help_cli.py",
}


def leaves() -> list[str]:
    """The commands that do something: those no other command extends (`card show`, not the group `card`)."""
    every = list(commands())
    return [c for c in every if not any(o.startswith(c + " ") for o in every)]


def uncontracted(verbs, cases, elsewhere) -> list[str]:
    """The verbs with no contract case, once those proved elsewhere are set aside."""
    covered = lambda v: any(line.split()[: len(v.split())] == v.split() for line, *_ in cases)  # noqa: E731
    return [v for v in verbs if v.split()[0] not in elsewhere and not covered(v)]


@pytest.fixture
def contract(world, cli):
    """The world of the contract: a board `idea` and its card 1, whose handler `card-handler` runs."""
    world.board("idea")
    cli("card", "create", "--title", "T", "--board", "idea")
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "reviewer.toml").write_text('instructions = "Tu relis."\n')  # an agent the board could recruit
    return cli


@pytest.mark.parametrize(("line", "code", "fragment"), CASES, ids=[c[0].split(" -")[0] for c in CASES])
def test_every_command_keeps_its_contract(contract, line, code, fragment):
    r = contract(*line.format(**FILL).split())
    assert r.exit_code == code and fragment in r.output
    assert code == 0 or fragment.isupper()  # a refusal is the brick's, with its code


@pytest.mark.proves("437:C5")
def test_every_verb_has_a_contract_case():
    assert uncontracted(leaves(), CASES, PROVED_ELSEWHERE) == []


@pytest.mark.proves("437:C5")
def test_the_completeness_guard_bites():
    cases = [("card show --id {card}", 0, "")]
    verbs = ["card show", "card list", "board show", "start", "plan list"]
    assert uncontracted(verbs, cases, {"start": "x"}) == ["card list", "board show", "plan list"]
