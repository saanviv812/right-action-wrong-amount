"""The support agent as a small LangGraph graph.

    start -> think -> (a tool call) -> end      the tool runs behind the gate
                   -> (a reply) -> compare with the record -> end
                                        |
                                        +-> think again, once

"Think" is one model call. "Compare" is Check two and uses no model.
"""

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from tau2.agent.llm_agent import LLMAgent
from tau2.data_model.message import MultiToolMessage, ToolMessage, UserMessage
from tau2.utils.llm_utils import generate

from agent.trace import step
from bank_state import tool_call
from checks.commitments import nudge, unfinished

SELF_CHECK = """

Before you call any tool that moves money or records a dollar amount, work the amount out again from the \
account records and the policy, and compare the two. Before you tell the customer that something is done, \
check that the tool call for it was made and succeeded. If either check fails, correct it first."""


class Turn(TypedDict):
    messages: list  # what the model reads
    reply: Any      # the model's latest answer
    nudged: bool


def accepted_tools(messages: list) -> list[str]:
    """Names of the calls in this chat that the bank's system accepted."""
    names = {c.id: tool_call(c.name, c.arguments)[0]
             for m in messages for c in (getattr(m, "tool_calls", None) or [])
             if not c.name.startswith("unlock_")}
    return [names[m.id] for m in messages if isinstance(m, ToolMessage) and m.id in names
            and not m.error and not (m.content or "").strip().lower().startswith("error")]


class BankAgent(LLMAgent):
    def __init__(self, *args, check_two: bool, self_check: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.check_two, self.self_check = check_two, self_check
        self.nudges: list[dict] = []
        self.graph = self.build_graph()

    @property
    def system_prompt(self) -> str:
        return super().system_prompt + (SELF_CHECK if self.self_check else "")

    def build_graph(self):
        graph = StateGraph(Turn)
        graph.add_node("think", self.think)
        graph.add_node("compare", self.compare)
        graph.add_edge(START, "think")
        graph.add_conditional_edges("think", self.after_think, ["compare", END])
        graph.add_conditional_edges("compare", lambda t: "think" if t["reply"] is None else END, ["think", END])
        return graph.compile()

    def think(self, turn: Turn) -> dict:
        with step("think", "generation", model=self.llm) as record:
            reply = generate(model=self.llm, tools=self.tools, messages=turn["messages"],
                             call_name="agent_response", **self.llm_args)
            record(output=reply.content or [c.name for c in reply.tool_calls or []], usage=reply.usage)
        return {"reply": reply}

    def after_think(self, turn: Turn) -> str:
        if self.check_two and not turn["nudged"] and not turn["reply"].tool_calls:
            return "compare"
        return END

    def compare(self, turn: Turn) -> dict:
        said = [m.content for m in turn["messages"] if m.role == "assistant" and m.content]
        findings = unfinished([*said, turn["reply"].content or ""], accepted_tools(turn["messages"]))
        if not findings:
            return {"nudged": True}
        note = nudge(findings)
        self.nudges.append({"draft": turn["reply"].content, "note": note})
        with step("check two", "guardrail", input=turn["reply"].content) as record:
            record(output=note)
        # The note is for this turn only. It never enters the saved conversation.
        extra = [turn["reply"], UserMessage(role="user", content=f"[Bank record check, not the customer]\n{note}")]
        return {"messages": turn["messages"] + extra, "reply": None, "nudged": True}

    def _generate_next_message(self, message, state):
        state.messages.extend(message.tool_messages if isinstance(message, MultiToolMessage) else [message])
        turn = {"messages": state.system_messages + state.messages, "reply": None, "nudged": False}
        return self.graph.invoke(turn)["reply"]
