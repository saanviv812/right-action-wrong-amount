import pytest

from fetch_published_calls import read_conversation

NAME = "apply_statement_credit_8472"


def chat(answer_id=None):
    answer = {"role": "tool", "content": "Credit applied"}
    if answer_id:
        answer["id"] = answer_id
    return {"messages": [
        {"role": "assistant", "tool_calls": [
            {"id": "a", "name": "KB_search", "arguments": {}},
            {"id": "b", "name": "call_discoverable_agent_tool",
             "arguments": {"agent_tool_name": NAME, "arguments": '{"amount": 5}'}}]},
        {"role": "tool", "content": "Error: nothing found"}, answer]}


def test_calls_are_paired_with_their_own_answer():
    kept = read_conversation(chat())
    call, = kept["calls"]
    assert call["args"] == {"amount": 5} and call["accepted"]
    assert kept["steps"] == [["did", NAME]]


def test_mismatched_ids_stop_the_script():
    with pytest.raises(ValueError):
        read_conversation(chat("other"))
