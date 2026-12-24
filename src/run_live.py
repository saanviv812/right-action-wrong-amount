"""Run conversations with a real model and score them with the benchmark.

Usage: python src/run_live.py pilot            5 open requests, two versions
Each conversation is saved before it is scored. A saved one is never run again,
so the script can be stopped and started when the daily limit is reached.
"""

import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import openai
from dotenv import load_dotenv
from loguru import logger
from tau2.data_model.simulation import SimulationRun
from tau2.data_model.tasks import Task
import tau2.evaluator.evaluator_nl_assertions as judge
from tau2.evaluator.evaluator import CommunicateScoring, EvaluationType, evaluate_simulation

from agent.conversation import build_conversation, env_settings
from agent.meter import DailyLimitReached
from bank_state import load_open_tasks, tool_call
from checks.recalculate import MOVES_MONEY

ROOT = Path(__file__).resolve().parent.parent
AGENT_MODEL = "gemini/gemini-3.5-flash-lite"
CUSTOMER_MODEL = "gemini/gemini-3.1-flash-lite"
SEED = 42
judge.DEFAULT_LLM_NL_ASSERTIONS = AGENT_MODEL  # the default judge is a paid model
judge.DEFAULT_LLM_NL_ASSERTIONS_ARGS = {"temperature": 0.0}


def pilot_tasks() -> list[dict]:
    """5 open requests, drawn with the fixed seed from those that need a covered credit."""
    def needs_credit(task: dict) -> bool:
        return any(tool_call(a["name"], a.get("arguments"))[0] in MOVES_MONEY and a["name"].startswith("call_")
                   for a in task["evaluation_criteria"].get("actions") or [])

    fitting = sorted((t for t in load_open_tasks() if needs_credit(t)), key=lambda t: t["id"])
    return random.Random(SEED).sample(fitting, 5)


def run_one(raw_task: dict, arm: str, number: int, folder: Path) -> dict:
    file = folder / arm / f"{raw_task['id']}_{number}.json"
    if file.exists():
        saved = json.loads(file.read_text(encoding="utf-8"))
    else:
        started = time.time()
        conversation = build_conversation(
            Task.model_validate(raw_task), arm, AGENT_MODEL, CUSTOMER_MODEL, SEED + number)
        simulation = conversation.run()
        saved = {"task": raw_task["id"], "arm": arm, "try": number, "seconds": round(time.time() - started, 1),
                 "simulation": simulation.model_dump(mode="json"), "gate_log": conversation.gate.log,
                 "nudges": conversation.agent.nudges}
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(saved), encoding="utf-8")
    if "reward" not in saved:
        task = Task.model_validate(raw_task)
        result = evaluate_simulation(
            simulation=SimulationRun.model_validate(saved["simulation"]), task=task, domain="banking_knowledge",
            evaluation_type=EvaluationType.ALL, solo_mode=False, env_kwargs=env_settings(task),
            communicate_scoring=CommunicateScoring())
        saved["reward"] = result.reward
        file.write_text(json.dumps(saved), encoding="utf-8")
    return saved


def describe(saved: dict) -> str:
    messages = saved["simulation"]["messages"]
    agent_calls = sum(m["role"] == "assistant" for m in messages)
    customer_calls = sum(m["role"] == "user" for m in messages)
    held = sum(line["held"] for line in saved["gate_log"])
    amounts = [f"{line['args'].get('amount', line['args'].get('amount_difference'))}:{line['decision']}"
               for line in saved["gate_log"]]
    return (f"{saved['task']} {saved['arm']:<11} solved={saved['reward']} agent={agent_calls} customer={customer_calls} "
            f"{saved['seconds']}s end={saved['simulation']['termination_reason']} held={held} "
            f"nudges={len(saved['nudges'])} amounts={amounts}")


def main() -> None:
    if sys.argv[1:] != ["pilot"]:
        sys.exit("Only the pilot can run before the freeze.")
    load_dotenv(ROOT / ".env")
    logger.remove()
    jobs = [(task, arm, 0) for arm in ("baseline", "code_checks") for task in pilot_tasks()]

    def work(job: tuple) -> str:
        try:
            return describe(run_one(*job, ROOT / "data" / "live" / "pilot"))
        except DailyLimitReached as stop:
            return f"{job[0]['id']} {job[1]} not run: {stop}"
        except openai.APIError as error:  # this chat is lost and can be run again, the others go on
            return f"{job[0]['id']} {job[1]} STOPPED BY THE MODEL SERVICE: {type(error).__name__}"

    with ThreadPoolExecutor(3) as pool:
        for line in pool.map(work, jobs):
            print(line, flush=True)


if __name__ == "__main__":
    main()
