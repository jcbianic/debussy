"""VibeLocal: the Kit in Mistral Vibe's words (argv and files), the launch's guards and environment, and, with a stand-in `vibe` that replays
the fixtures, a whole run through the supervisor (launch, observe, resume, stop). The stand-in's stream is the hand-made one of
`fixtures/vibe/derive-du-code/`, not an observed one."""

import json
import os
import stat
import subprocess
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

import pytest

from debussy.kernel.settings import Settings
from debussy.kernel.work import Work
from debussy.session import Hook, Kit
from debussy.session.places import PlaceKey
from debussy.session.runner import Launch, LaunchError, Ref
from debussy.session.vibe import VibeLocal

FIXTURES = Path(__file__).parent / "fixtures" / "vibe" / "derive-du-code"
NATIVE = "5b0f6d0e-7f0a-4c61-9a52-0d3c1f6e2a11"
SHELL_KEY = "sk-the-developers-shell-key"


def a_work(tmp_path) -> Work:
    return Work.of(Settings(home=None, runtime=tmp_path / "data"), tmp=tmp_path / "tmp")


def runner(tmp_path, *, key=True, vibe="vibe") -> VibeLocal:
    home = tmp_path / "vibe-home"
    home.mkdir(exist_ok=True)
    if key:
        (home / ".env").write_text("OTHER=1\nMISTRAL_API_KEY=sk-of-the-instance\n")
    return VibeLocal(tmp_path / "logs", work=a_work(tmp_path), vibe=vibe, vibe_dir=home)


def launch(tmp_path, kit=None, **kw) -> Launch:
    return Launch(
        session="s-1",
        run="r-1",
        told=(("go", ()),),
        cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")),
        model="sonnet",
        harness="vibe",
        kit=kit,
        **kw,
    )


def words(tmp_path, kit=None, resume=False, **kw) -> list[str]:
    """What the launch adds to Vibe's command line, from the common head (`-p ...`) on."""
    return runner(tmp_path).translate(launch(tmp_path, kit, **kw), resume=resume)


def values(args: list[str], flag: str) -> list[str]:
    return [args[i + 1] for i, a in enumerate(args) if a == flag]


def profile(tmp_path: Path, args: list[str]) -> dict[str, Any]:
    (name,) = values(args, "--agent")
    return tomllib.loads((tmp_path / "vibe-home" / "agents" / f"{name}.toml").read_text())


# ------------------------------------------------------------------ the Kit in Vibe's words


def test_a_session_with_no_kit_adds_only_the_run_flags_and_trusts_the_folder(tmp_path):
    args = words(tmp_path)
    assert args[:7] == [
        "-p",
        "--prompt-file",
        str(tmp_path / "logs" / "r-1.prompt"),
        "--output",
        "streaming",
        "--output-dir",
        str(tmp_path / "logs" / "r-1.out"),
    ]
    assert "--auto-approve" in args and "--trust" in args
    assert "--agent" not in args and "--enabled-tools" not in args and "--disabled-tools" not in args
    assert "--model" not in args  # the model of the launch is the instance's Claude default: not a Vibe alias


def test_the_model_and_the_effort_are_given_at_birth_only(tmp_path):
    kit = Kit(agent="a", model="mistral-medium-3.5", effort="high")
    born = words(tmp_path, kit)
    assert values(born, "--model") == ["mistral-medium-3.5"] and values(born, "--thinking") == ["high"]
    resumed = words(tmp_path, kit, resume=True)  # Vibe refuses both on a resume
    assert "--model" not in resumed and "--thinking" not in resumed


def test_the_effort_of_the_session_comes_before_the_one_the_agent_declares(tmp_path):
    assert values(words(tmp_path, Kit(agent="a", effort="low"), effort="max"), "--thinking") == ["max"]


def test_a_resume_goes_by_the_native_id(tmp_path):
    args = runner(tmp_path).translate(launch(tmp_path), resume=True, native=NATIVE)
    assert values(args, "--resume") == [NATIVE]


def test_the_tools_an_agent_has_are_the_only_ones_enabled_in_vibe_names(tmp_path):
    args = words(tmp_path, Kit(agent="a", tools=("Read", "Edit", "Bash", "Glob", "Grep", "NotebookEdit")))
    assert values(args, "--enabled-tools") == [
        "read_file",
        "edit",
        "bash",
        "grep",
    ]  # Glob and Grep are one tool; one with no twin is left out


def test_an_agent_with_no_tool_at_all_has_none_enabled(tmp_path):
    assert values(words(tmp_path, Kit(agent="a", tools=())), "--enabled-tools") == ["none"]


def test_the_tools_an_agent_never_has_are_disabled_whole(tmp_path):
    args = words(tmp_path, Kit(agent="a", denied=("WebFetch", "Task")))
    assert values(args, "--disabled-tools") == ["web_fetch", "task"]


def test_a_denial_by_pattern_is_not_held_and_denies_nothing(tmp_path):
    """Vibe's profile keeps nothing of a tool's allow and deny lists (it only narrows a tool's permission): `Bash(rm *)` has no twin, and
    turning Bash off would deny more than was asked. Declared, not proved (ADR 0090)."""
    args = words(tmp_path, Kit(agent="a", denied=("Bash(rm *)", "WebFetch")))
    assert values(args, "--disabled-tools") == ["web_fetch"]


@pytest.mark.proves("428:C8")
def test_the_hooks_of_a_kit_are_not_held_and_translate_to_nothing(tmp_path):
    """Vibe has no twin of a hook: declared as `hook` in `unheld`, passed nowhere (ADR 0090, ADR 0118)."""
    hook = Hook(event="PreToolUse", matcher="Bash", command="instance:hooks/guard.py")
    assert words(tmp_path, Kit(agent="a", hooks=(hook,))) == words(tmp_path, Kit(agent="a"))
    assert "hook" in runner(tmp_path).traits()[0].unheld


def test_a_read_only_agent_has_only_the_tools_that_do_not_write(tmp_path):
    args = words(tmp_path, Kit(agent="a", tools=("Read", "Grep"), denied=("Bash(read *)",)))
    assert values(args, "--enabled-tools") == ["read_file", "grep"] and "--disabled-tools" not in args


def test_the_instructions_go_in_a_profile_chosen_by_name_and_do_not_replace_vibe_s_own(tmp_path):
    args = words(tmp_path, Kit(agent="verdi", instructions="Tu es Verdi.\nTu écris « bien »."))
    p = profile(tmp_path, args)
    assert p["instructions"] == "Tu es Verdi.\nTu écris « bien »."
    assert "--system-prompt-file" not in args
    assert values(args, "--agent")[0].startswith("debussy-verdi-")


def test_the_profile_is_kept_by_what_it_holds(tmp_path):
    a = values(words(tmp_path, Kit(agent="verdi", instructions="Un.")), "--agent")
    again = values(words(tmp_path, Kit(agent="verdi", instructions="Un.")), "--agent")
    other = values(words(tmp_path, Kit(agent="verdi", instructions="Deux.")), "--agent")
    assert a == again and a != other


def test_the_context_file_of_the_repository_is_added_to_the_instructions_since_vibe_reads_no_claude_md(tmp_path):
    p = profile(tmp_path, words(tmp_path, Kit(agent="a", instructions="Tu es A.", isolated=True, context="# Le dépôt\nRègles.")))
    assert p["instructions"] == "Tu es A.\n\n# Le dépôt\nRègles."


def test_instructions_too_long_for_vibe_fail_the_launch_rather_than_being_cut(tmp_path):
    with pytest.raises(LaunchError) as e:
        words(tmp_path, Kit(agent="a", instructions="x" * 65_537))
    assert "65536" in e.value.why


def test_the_skills_of_an_agent_that_is_not_isolated_are_the_only_ones_enabled(tmp_path):
    p = profile(tmp_path, words(tmp_path, Kit(agent="a", skills=("tdd", "review"))))
    assert p["enabled_skills"] == ["tdd", "review"] and "skill_paths" not in p


def test_an_agent_with_no_skill_enables_one_that_no_skill_has_since_an_empty_list_enables_all(tmp_path):
    (name,) = {tuple(profile(tmp_path, words(tmp_path, Kit(agent="a", skills=()))).get("enabled_skills", ()))}
    assert len(name) == 1 and name[0] not in ("", "*")  # a pattern that matches nothing


def test_an_isolated_agent_is_given_its_skills_alone_and_the_repository_is_not_trusted(tmp_path):
    tdd = tmp_path / "installed" / "tdd"
    tdd.mkdir(parents=True)
    (tdd / "SKILL.md").write_text("---\nname: tdd\n---\nRed, green.")
    (tdd / ".git").mkdir()
    args = words(tmp_path, Kit(agent="a", isolated=True, folders={"tdd": PlaceKey("local:" + str(tdd).lstrip("/"))}))
    p = profile(tmp_path, args)
    (sets,) = p["skill_paths"]
    assert p["enabled_skills"] == ["tdd"] and (Path(sets) / "tdd" / "SKILL.md").read_text().endswith("Red, green.")
    assert not (Path(sets) / "tdd" / ".git").exists()
    assert "--trust" not in args  # its `.vibe/skills`, `.agents/skills`, hooks and servers stay unread


def test_an_isolated_agent_with_no_skill_installed_has_none(tmp_path):
    p = profile(tmp_path, words(tmp_path, Kit(agent="a", isolated=True, instructions="x")))
    assert "skill_paths" not in p and len(p["enabled_skills"]) == 1


# ------------------------------------------------------------------ the launch's guards and environment


NO_KEY = "Mistral Vibe n'est pas connecté : sa clé manque."
NO_EXE = "vibe introuvable sur cette machine (DEBUSSY_VIBE)."


def test_vibe_says_why_it_cannot_launch_without_its_key(tmp_path):
    stub = _stub(tmp_path, "pass")
    assert runner(tmp_path, key=False, vibe=str(stub)).ready("vibe") == NO_KEY


def test_vibe_says_why_it_cannot_launch_without_its_executable(tmp_path):
    assert runner(tmp_path, vibe=str(tmp_path / "nowhere" / "vibe")).ready("vibe") == NO_EXE


def test_a_ready_vibe_says_nothing(tmp_path):
    assert runner(tmp_path, vibe=str(_stub(tmp_path, "pass"))).ready("vibe") == ""


def test_a_launch_refused_says_the_words_ready_says(tmp_path):
    """One rule: the guard of the launch and the reason shown are the same words, and the key's name is in neither."""
    for kw in ({"key": False}, {"vibe": str(tmp_path / "nowhere" / "vibe")}):
        r = runner(tmp_path, **({"vibe": str(_stub(tmp_path, "pass"))} | kw))
        with pytest.raises(LaunchError) as e:
            r.launch(launch(tmp_path))
        assert e.value.why == r.ready("vibe") != ""
        assert "MISTRAL_API_KEY" not in e.value.why


def test_the_environment_of_a_run_has_the_instance_s_vibe_home_and_not_the_shells_key(tmp_path, monkeypatch):
    stub = _stub(tmp_path, "pass")
    monkeypatch.setenv("MISTRAL_API_KEY", SHELL_KEY)
    monkeypatch.delenv("DEBUSSY_JOB_ID", raising=False)  # the suite may run under a job, which carries its own
    monkeypatch.setenv("VIBE_HOME", "/home/dev/.vibe")
    seen: dict[str, str] = {}
    real = subprocess.Popen

    def spy(*a, **kw):
        seen.update(kw["env"])
        return real(*a, **kw)

    monkeypatch.setattr(subprocess, "Popen", spy)
    ref = runner(tmp_path, vibe=str(stub)).launch(launch(tmp_path))
    assert ref.harness == "vibe"
    assert "MISTRAL_API_KEY" not in seen and SHELL_KEY not in json.dumps(seen)
    assert seen["VIBE_HOME"] == str(tmp_path / "vibe-home")
    assert sorted(k for k in seen if k.startswith("DEBUSSY_")) == ["DEBUSSY_TOKEN"]  # the work knows its token and nothing else
    assert seen["PATH"].split(os.pathsep)[0] == str(a_work(tmp_path).bin)  # the launcher first


# ------------------------------------------------------------------ a whole run, through the supervisor, on a stand-in vibe


def _stub(tmp_path: Path, body: str) -> Path:
    stub = tmp_path / "bin" / "vibe"
    stub.parent.mkdir(exist_ok=True)
    stub.write_text(f"#!{sys.executable}\nimport json, os, sys, signal, subprocess, shutil, time\nfrom pathlib import Path\n{body}\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    return stub


REPLAY = f"""
argv = sys.argv[1:]
def val(flag):
    return argv[argv.index(flag) + 1] if flag in argv else None
out = Path(val('--output-dir')); out.mkdir(parents=True, exist_ok=True)
fixture = Path({str(FIXTURES)!r}) / ('resume' if '--resume' in argv else 'new-run')
sys.stdout.write((fixture / 'stdout.jsonl').read_text()); sys.stdout.flush()
(out / 'export.json').write_text((fixture / 'export.json').read_text())
shell = subprocess.run(['bash', '-c', 'command -v debussy'], capture_output=True, text=True).stdout.strip()
(out / 'seen.json').write_text(json.dumps({{'argv': argv, 'home': os.environ.get('VIBE_HOME'), 'key': 'MISTRAL_API_KEY' in os.environ,
    'debussy': shell, 'prompt': Path(val('--prompt-file')).read_text()}}))
"""


def _wait(r, ref: Ref):
    for _ in range(1000):
        ev = r.observe(ref)
        if ev.exit_code is not None and not ev.alive:  # the supervisor writes the code, then exits: wait for both
            return ev
        time.sleep(0.01)
    raise AssertionError("the run did not end")


@pytest.mark.slow
def test_a_run_is_launched_observed_and_resumed_on_a_stand_in_vibe(tmp_path, monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", SHELL_KEY)
    r = runner(tmp_path, vibe=str(_stub(tmp_path, REPLAY)))
    first = r.launch(launch(tmp_path))
    ev = _wait(r, first)
    assert ev.exit_code == 0 and not ev.alive
    assert (ev.native, ev.summary.cost, ev.summary.per_run, ev.summary.result) == (NATIVE, 0.0123, True, "Bonjour !")
    seen = json.loads((tmp_path / "logs" / "r-1.out" / "seen.json").read_text())
    assert seen["prompt"] == "go" and seen["home"] == str(tmp_path / "vibe-home") and seen["key"] is False
    assert seen["debussy"] == str(a_work(tmp_path).bin / "debussy")  # `command -v debussy` in the agent's bash: the launcher
    assert "--resume" not in seen["argv"]
    again = Launch(
        session="s-1", run="r-2", told=(("encore", ()),), cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")), model="sonnet", harness="vibe"
    )
    second = r.send(NATIVE, again)
    ev2 = _wait(r, Ref("r-2", second.pid, "s-1", None, "vibe", NATIVE))
    assert json.loads((tmp_path / "logs" / "r-2.out" / "seen.json").read_text())["argv"].count("--resume") == 1
    assert (ev2.native, ev2.summary.cost) == (NATIVE, 0.0041)  # the run's own, not the session's cumulative


@pytest.mark.slow
def test_a_run_is_stopped_by_sigterm_to_its_group_and_vibe_writes_its_export(tmp_path):
    body = f"""
argv = sys.argv[1:]
out = Path(argv[argv.index('--output-dir') + 1]); out.mkdir(parents=True, exist_ok=True)
fixture = Path({str(FIXTURES)!r}) / 'sigterm'
def stop(*_):
    (out / 'export.json').write_text((fixture / 'export.json').read_text())
    sys.exit(3)
signal.signal(signal.SIGTERM, stop)
sys.stdout.write((fixture / 'stdout.jsonl').read_text()); sys.stdout.flush()
Path({str(tmp_path / "up")!r}).write_text('1')
time.sleep(30)
"""
    r = runner(tmp_path, vibe=str(_stub(tmp_path, body)))
    ref = r.launch(launch(tmp_path))
    for _ in range(500):
        if (tmp_path / "up").exists():
            break
        time.sleep(0.01)
    assert r.observe(ref).alive and r.observe(ref).native == NATIVE  # the id is known before the run ends
    r.kill(ref)  # the signal reaches the supervisor too, as with Claude: no exit code is written, and the ledger already says `stopped`
    for _ in range(500):
        ev = r.observe(ref)
        if not ev.alive and (tmp_path / "logs" / "r-1.out" / "export.json").exists():
            break
        time.sleep(0.01)
    assert not ev.alive and ev.exit_code is None
    assert ev.summary.error is False and ev.summary.cost == 0.0007  # `terminated`: Vibe wrote its export on the way out


def test_a_kit_with_plugins_launches_vibe_without_them(tmp_path):
    kit = Kit(agent="a", plugins={"impeccable": PlaceKey("local:x")})
    assert words(tmp_path, kit) == words(tmp_path, Kit(agent="a"))
