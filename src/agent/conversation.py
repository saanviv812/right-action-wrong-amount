"""Run one benchmark conversation with our agent, gate and customer simulator."""

import asyncio
import copy

import tau2.utils.llm_utils as llm_utils
from tau2.data_model.message import ToolCall, ToolMessage
from tau2.data_model.tasks import Task
from tau2.orchestrator.orchestrator import Orchestrator
from tau2.runner.build import _derive_read_log_allowlist, build_environment, build_user

from agent.bank_server import build_server, call_many
from agent.gate import Answer, Gate
from agent.graph import BankAgent
from agent.meter import Meter
from agent.trace import step

ARMS = {  # name: (gate on, Check two on, self-check paragraph on)
    "baseline": (False, False, False),
    "self_check": (False, False, True),
    "code_checks": (True, True, False),
}
# The only tables the checks may read. The benchmark keeps other lists beside
# them, including one that is built from the expected actions.
TABLES = ("accounts", "credit_card_accounts", "bank_account_transaction_history")


class CheckedOrchestrator(Orchestrator):
    """The benchmark's own loop, with agent tool calls sent through the MCP server."""

    def __init__(self, *args, checks_on: bool, **kwargs):
        super().__init__(*args, **kwargs)
        self.gate = Gate(self.read_tables, self.run_tool, checks_on)
        self.server = build_server(self.tool_list, self.gate)

    def read_tables(self) -> dict:
        return {name: copy.deepcopy(getattr(self.environment.tools.db, name).data) for name in TABLES}

    def tool_list(self) -> list[dict]:
        return [tool.openai_schema["function"] for tool in self.environment.get_tools()]

    def run_tool(self, name: str, arguments: dict) -> Answer:
        result = self.environment.get_response(ToolCall(name=name, arguments=arguments))
        return Answer(result.content or "", error=result.error)

    def _execute_tool_calls(self, tool_calls: list[ToolCall]) -> list[ToolMessage]:
        if tool_calls[0].requestor != "assistant":
            return super()._execute_tool_calls(tool_calls)
        replies = asyncio.run(call_many(self.server, [(c.name, c.arguments) for c in tool_calls]))
        results = []
        for call, reply in zip(tool_calls, replies, strict=True):
            with step(call.name, "tool", input=call.arguments) as record:
                record(output=reply["text"])
            # A held call is not the bank's error, so it does not count as one.
            self.num_errors += reply["error"] and not reply["held"]
            results.append(ToolMessage(
                id=call.id, role="tool", content=reply["text"], requestor="assistant", error=reply["error"],
                execution_status="rejected" if reply["held"] else "executed"))
        return results


def env_settings(task: Task) -> dict:
    return {"retrieval_variant": "bm25", "task": task, "read_log_allowlist": _derive_read_log_allowlist(task)}


def build_conversation(task: Task, arm: str, agent_model: str, customer_model: str, seed: int) -> CheckedOrchestrator:
    gate_on, check_two, self_check = ARMS[arm]
    if not isinstance(llm_utils.completion, Meter):
        llm_utils.completion = Meter()
    environment = build_environment("banking_knowledge", env_kwargs=env_settings(task))
    agent = BankAgent(tools=environment.get_tools(), domain_policy=environment.get_policy(), llm=agent_model,
                      llm_args={"temperature": 0.0}, check_two=check_two, self_check=self_check)
    customer = build_user("user_simulator", environment, task, llm=customer_model, llm_args={"temperature": 0.0})
    return CheckedOrchestrator(domain="banking_knowledge", agent=agent, user=customer, environment=environment,
                               task=task, max_steps=120, max_errors=10, seed=seed, checks_on=gate_on)
