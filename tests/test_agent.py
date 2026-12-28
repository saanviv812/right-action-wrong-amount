"""The whole loop with scripted replies in place of a model. No key is needed."""

import json
from pathlib import Path

import pytest

from bank_state import BANK, load_open_tasks

# Skipped only when the benchmark was never downloaded. A broken install has to fail.
if not BANK.exists():
    pytest.skip("the benchmark is not downloaded", allow_module_level=True)

import agent.graph as graph  # noqa: E402
from agent.conversation import build_conversation, env_settings  # noqa: E402
from agent.meter import DailyLimitReached, Meter  # noqa: E402
from tau2.data_model.message import AssistantMessage, ToolCall, UserMessage  # noqa: E402
from tau2.data_model.tasks import Task  # noqa: E402
from tau2.runner.build import build_environment  # noqa: E402

TASK = next(t for t in load_open_tasks() if t["id"] == "task_095")
CREDIT = "apply_savings_account_credit_6831"


def credit(amount, number):
    inner = {"account_id": "sav_lm83h7k2p5_gold", "amount": amount, "credit_type": "interest_correction"}
    return ToolCall(id=f"c{number}", name="call_discoverable_agent_tool",
                    arguments={"agent_tool_name": CREDIT, "arguments": json.dumps(inner)})


def unlock():
    return ToolCall(id="u", name="unlock_discoverable_agent_tool", arguments={"agent_tool_name": CREDIT})


def balance(conversation):
    return conversation.environment.tools.db.accounts.data["sav_lm83h7k2p5_gold"]["current_holdings"]


def test_held_call_moves_no_money_and_scoring_agrees():
    task = Task.model_validate(TASK)
    conversation = build_conversation(task, "code_checks", "none", "none", 1)
    conversation.environment.set_state(task.initial_state.initialization_data, None, [])
    calls = [unlock(), credit(203.40, 1), credit(98.00, 2)]
    results = conversation._execute_tool_calls(calls)
    assert [r.execution_status for r in results] == ["executed", "rejected", "executed"]
    assert conversation.num_errors == 0
    assert balance(conversation) == "96098.00"

    # The benchmark runs the saved chat again to score it. Both must end the same.
    again = build_environment("banking_knowledge", env_kwargs=env_settings(task))
    again.set_state(task.initial_state.initialization_data, None,
                    [AssistantMessage(role="assistant", tool_calls=calls), *results])
    assert again.get_db_hash() == conversation.environment.get_db_hash()


def test_checks_cannot_see_answers():
    """Change every expected action. Each decision must stay the same."""
    changed = json.loads(json.dumps(TASK).replace("98.00", "203.40").replace("98.0", "203.40"))
    changed["evaluation_criteria"]["actions"] = changed["evaluation_criteria"]["actions"][:1]
    decisions = []
    for raw in (TASK, changed):
        task = Task.model_validate(raw)
        conversation = build_conversation(task, "code_checks", "none", "none", 1)
        conversation.environment.set_state(task.initial_state.initialization_data, None, [])
        conversation._execute_tool_calls([unlock(), credit(203.40, 1), credit(98.00, 2)])
        decisions.append([(line["decision"], line["allowed"]) for line in conversation.gate.log])
        assert set(conversation.read_tables()) == {"accounts", "credit_card_accounts", "bank_account_transaction_history"}
    assert decisions[0] == decisions[1] == [("hold", ["98.00"]), ("allow", ["98.00"])]
    source = "".join(p.read_text(encoding="utf-8") for p in (Path(graph.__file__).parent).glob("*.py"))
    assert "evaluation_criteria" not in source and "reward" not in source


def scripted(monkeypatch, texts):
    seen = []

    def fake(messages, **_):
        seen.append(messages)
        return AssistantMessage(role="assistant", content=texts[len(seen) - 1])

    monkeypatch.setattr(graph, "generate", fake)
    return seen


@pytest.mark.parametrize("arm, model_calls", [("code_checks", 2), ("baseline", 1)])
def test_check_two_asks_once_and_only_when_it_is_on(monkeypatch, arm, model_calls):
    seen = scripted(monkeypatch, ["I've filed the dispute for you.", "I've filed the dispute, truly."])
    agent = build_conversation(Task.model_validate(TASK), arm, "none", "none", 1).agent
    state = agent.get_init_state()
    agent.generate_next_message(UserMessage(role="user", content="Please dispute it."), state)
    assert len(seen) == model_calls and len(state.messages) == 2
    assert len(agent.nudges) == model_calls - 1


def test_meter_stops_before_the_daily_limit(tmp_path):
    meter = Meter(complete=lambda **_: "ok", file=tmp_path / "q.json", per_minute=99, per_day=2)
    assert [meter(model="m"), meter(model="m")] == ["ok", "ok"]
    with pytest.raises(DailyLimitReached):
        meter(model="m")


def test_two_meters_on_one_file_share_the_count(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    meters = [Meter(complete=lambda **_: "ok", file=tmp_path / "q.db", per_minute=999, per_day=60) for _ in range(2)]

    def ask(number):
        try:
            return meters[number % 2](model="m")
        except DailyLimitReached:
            return "stopped"

    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(ask, range(80)))
    assert (answers.count("ok"), answers.count("stopped")) == (60, 20)


def test_meter_waits_when_too_many_tokens_were_sent(tmp_path):
    meter = Meter(complete=lambda **_: "ok", file=tmp_path / "q.db", per_minute=99, per_day=99, tokens_per_minute=1000)
    assert meter.wait_for("m", 900) == 0
    assert meter.wait_for("m", 200) > 50
    assert meter.wait_for("other", 200) == 0
