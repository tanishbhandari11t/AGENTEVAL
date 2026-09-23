from agenteval import StepType, Tracer, get_current_trace, trace_llm, trace_tool


@trace_tool
def search_code(query: str) -> list[str]:
    return ["auth.py", "middleware.py"]


@trace_llm
def call_model(prompt: str, model: str = "gpt-4o-mini"):
    return {
        "content": "ok",
        "model": model,
        "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
    }


def test_trace_tool_records_call_and_result() -> None:
    tracer = Tracer()
    with tracer.start_trace("t", agent_name="demo") as trace:
        files = search_code("authentication bug")
    assert files == ["auth.py", "middleware.py"]
    assert [step.type for step in trace.steps] == [StepType.TOOL_CALL, StepType.TOOL_RESULT]
    assert trace.steps[0].input["query"] == "authentication bug"
    assert get_current_trace() is None


def test_trace_llm_records_tokens() -> None:
    tracer = Tracer()
    with tracer.start_trace("t", agent_name="demo") as trace:
        call_model("hello")
    step = trace.steps[0]
    assert step.type is StepType.LLM_CALL
    assert step.input_tokens == 10
    assert step.output_tokens == 4
    assert step.model == "gpt-4o-mini"


def test_trace_tool_records_exceptions() -> None:
    @trace_tool
    def boom() -> None:
        raise ValueError("nope")

    tracer = Tracer()
    with tracer.start_trace("t", agent_name="demo") as trace:
        try:
            boom()
        except ValueError:
            pass
    assert trace.steps[-1].type is StepType.ERROR
    assert "nope" in (trace.steps[-1].error or "")
