"""Server flow with mocked partners: no CLI is started, no credits spent."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from cross_debate import server, state
from cross_debate.runners import RunnerError
from cross_debate.runners.antigravity_runner import AntigravityRunner


class FakeRunner:
    def __init__(self, name, answers):
        self.name, self.answers, self.prompts = name, list(answers), []

    async def run(self, exe, prompt, cwd, timeout):
        self.prompts.append(prompt)
        return self.answers.pop(0)


CTX = SimpleNamespace(session=SimpleNamespace(client_params=SimpleNamespace(clientInfo=SimpleNamespace(name="claude-code"))))


@pytest.fixture
def partner(monkeypatch):
    def install(answers, partners=("antigravity",)):
        fakes = {p: FakeRunner(p, answers) for p in partners}
        monkeypatch.setattr(server, "RUNNERS", fakes)
        monkeypatch.setattr(server, "available", lambda ctx: ("claude", {p: f"/bin/{p}" for p in partners}))
        return fakes
    return install


def plan(tmp_path, **kw):
    return asyncio.run(server.debate_plan(CTX, kw.pop("proposal", "Use SQLite."), project_dir=str(tmp_path), **kw))


def test_recursive_call_is_blocked(tmp_path, partner, monkeypatch):
    partner(["VERDICT: APPROVE"])
    monkeypatch.setenv("CROSS_DEBATE_ACTIVE", "1")
    with pytest.raises(RuntimeError, match="recursive"):
        plan(tmp_path)


def test_early_exit_on_approve(tmp_path, partner):
    partner(["VERDICT: APPROVE\nAGREEMENTS:\n- fine\nOBJECTIONS:\n- [low] naming"])
    out = plan(tmp_path)
    assert out["verdict"] == "APPROVE" and out["done"] and out["round"] == 1


def test_approve_with_high_objection_is_not_done(tmp_path, partner):
    partner(["VERDICT: APPROVE\nOBJECTIONS:\n- [high] no auth"])
    assert plan(tmp_path)["done"] is False


def test_round_two_remembers_round_one(tmp_path, partner):
    fakes = partner(["VERDICT: CHALLENGE\nOBJECTIONS:\n- [high] plain-text passwords", "VERDICT: APPROVE"])
    first = plan(tmp_path, proposal="Store passwords in plain text.")
    assert first["done"] is False
    second = plan(tmp_path, proposal="Hash passwords with Argon2id.", debate_id=first["debate_id"])
    assert second["round"] == 2 and second["done"] is True
    prompt2 = fakes["antigravity"].prompts[1]
    assert "Store passwords in plain text." in prompt2 and "plain-text passwords" in prompt2
    assert "Hash passwords with Argon2id." in prompt2


def test_stops_at_max_rounds(tmp_path, partner):
    partner(["VERDICT: BLOCK\n- [high] a", "VERDICT: BLOCK\n- [high] b"])
    first = plan(tmp_path)
    second = plan(tmp_path, debate_id=first["debate_id"])
    assert second["done"] is True
    assert plan(tmp_path, debate_id=first["debate_id"])["status"] == "finished"


def test_unknown_debate_id(tmp_path, partner):
    partner([])
    with pytest.raises(ValueError, match="unknown"):
        plan(tmp_path, debate_id="nope")


def test_multiple_partners_ask_user_then_use_preference(tmp_path, partner, monkeypatch):
    partner(["VERDICT: APPROVE"], partners=("antigravity", "codex"))
    assert plan(tmp_path)["status"] == "choose_partner"
    state.update({"partner": "codex"})
    assert plan(tmp_path)["partner"] == "codex"


def test_single_partner_is_automatic(tmp_path, partner):
    partner(["VERDICT: APPROVE"])
    assert plan(tmp_path)["partner"] == "antigravity"


def test_files_outside_project_rejected(tmp_path, partner):
    partner(["VERDICT: APPROVE"])
    with pytest.raises(ValueError, match="outside"):
        plan(tmp_path, files=["../secret.txt"])


def test_rounds_are_logged_in_project(tmp_path, partner):
    partner(["VERDICT: BLOCK\n- [high] plain-text passwords", "VERDICT: APPROVE"])
    first = plan(tmp_path, proposal="Store passwords in plain text.")
    plan(tmp_path, proposal="Hash with Argon2id.", debate_id=first["debate_id"])
    folder = tmp_path / ".cross-debate"
    log = (folder / "debates.md").read_text("utf-8")
    assert first["log_file"].endswith("debates.md")
    assert (folder / ".gitignore").read_text("utf-8") == "*\n"  # stays local unless the user opts in
    assert log.count(f"plan debate `{first['debate_id']}`") == 2
    assert "round 1/2 · claude vs antigravity · BLOCK (open)" in log and "round 2/2" in log and "APPROVE (final)" in log
    # newest first: agents read from the top
    assert log.index("Hash with Argon2id.") < log.index("Store passwords in plain text.") < log.index("plain-text passwords")
    assert not list(folder.glob("*.tmp"))


def test_log_failure_keeps_the_answer(tmp_path, partner):
    partner(["VERDICT: APPROVE"])
    (tmp_path / ".cross-debate").write_text("a file where the folder should be")
    out = plan(tmp_path)
    assert out["verdict"] == "APPROVE" and out["log_file"].startswith("not saved")


def test_project_dir_must_be_absolute(tmp_path, partner):
    partner(["VERDICT: APPROVE"])
    for bad in ("", "relative/dir"):
        with pytest.raises(ValueError, match="absolute"):
            asyncio.run(server.debate_plan(CTX, "p", project_dir=bad))


def test_secret_files_rejected(tmp_path, partner):
    partner(["VERDICT: APPROVE"])
    for secret in (".env", "config/.env.production", "certs/server.pem", "keys/id_rsa"):
        with pytest.raises(ValueError, match="secret"):
            plan(tmp_path, files=[secret])


def test_debate_code_without_commits_uses_files(tmp_path, partner):
    fakes = partner(["VERDICT: APPROVE"])
    asyncio.run(server.debate_code(CTX, "new app", project_dir=str(tmp_path), files=["app.py"]))
    assert "no commit yet" in fakes["antigravity"].prompts[0] and "- app.py" in fakes["antigravity"].prompts[0]
    with pytest.raises(ValueError, match="nothing to review"):
        asyncio.run(server.debate_code(CTX, "nothing", project_dir=str(tmp_path)))


def test_debate_code_filters_diff(tmp_path, partner):
    fakes = partner(["VERDICT: APPROVE"])
    diff = "diff --git a/app.py b/app.py\n+print(1)\ndiff --git a/uv.lock b/uv.lock\n+LOCKDATA\n"
    asyncio.run(server.debate_code(CTX, "added print", project_dir=str(tmp_path), git_diff=diff))
    prompt = fakes["antigravity"].prompts[0]
    assert "+print(1)" in prompt and "LOCKDATA" not in prompt and "uv.lock" in prompt


def test_configure_saves_default(tmp_path, partner):
    partner([])
    server.configure_debate(CTX, enabled=True, trigger="on_code", partner="antigravity", save_default=True)
    saved = json.loads(state.config_path().read_text("utf-8"))
    assert saved == {"enabled": True, "trigger": "on_code", "partner": "antigravity"}
    assert "ON (trigger: on_code)" in server.build_instructions()


def test_configure_rejects_bad_values(partner):
    partner([])
    for bad in ({"trigger": "always"}, {"max_rounds": 9}, {"partner": "claude"}):
        with pytest.raises(ValueError):
            server.configure_debate(CTX, **bad)


def test_antigravity_parses_stream_json():
    out = "\n".join([
        json.dumps({"event": "init"}),
        json.dumps({"event": "step_update"}),
        json.dumps({"event": "result", "result": {"status": "SUCCESS", "response": "VERDICT: BLOCK\n"}}),
    ])
    assert AntigravityRunner().parse(out) == "VERDICT: BLOCK"
    with pytest.raises(RunnerError, match="boom"):
        AntigravityRunner().parse(json.dumps({"event": "result", "result": {"status": "ERROR", "error": "boom"}}))
    assert json.loads(AntigravityRunner().encode("ciao è"))["message"]["content"] == "ciao è"


def test_partner_edits_come_back_as_patch_and_never_touch_the_project(tmp_path, partner, monkeypatch):
    (tmp_path / "app.py").write_text("x = 1\n", "utf-8")

    class EditingRunner(FakeRunner):
        async def run(self, exe, prompt, cwd, timeout):
            (Path(cwd) / "app.py").write_text("x = 2\n", "utf-8")  # partner tries a fix in its copy
            return "VERDICT: CHALLENGE\nOBJECTIONS:\n- [medium] x must be 2"

    partner([])
    monkeypatch.setattr(server, "RUNNERS", {"antigravity": EditingRunner("antigravity", [])})
    out = plan(tmp_path)
    assert "+x = 2" in out["partner_patch"]
    assert (tmp_path / "app.py").read_text("utf-8") == "x = 1\n"
    assert "Patch proposed by antigravity" in (tmp_path / state.LOG_FILE).read_text("utf-8")


def test_user_gets_real_paths_but_partner_history_keeps_copy_paths(tmp_path, partner, monkeypatch):
    project = tmp_path / "proj"
    project.mkdir()

    class LinkingRunner(FakeRunner):
        async def run(self, exe, prompt, cwd, timeout):
            self.prompts.append(prompt)
            return f"VERDICT: CHALLENGE\nOBJECTIONS:\n- [high] bug in {Path(cwd) / 'app.py'}"

    partner([])
    fake = LinkingRunner("antigravity", [])
    monkeypatch.setattr(server, "RUNNERS", {"antigravity": fake})
    first = plan(project)
    assert str(project / "app.py") in first["response"]  # the user can open it
    plan(project, proposal="Fixed.", debate_id=first["debate_id"])
    assert str(project) not in fake.prompts[1]  # round 2 never points the partner at the real project
