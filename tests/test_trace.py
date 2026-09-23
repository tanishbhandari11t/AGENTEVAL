from agenteval import StepType, Tracer


def test_trace_records_steps_and_tokens() -> None:
    tracer = Tracer()
    with tracer.start_trace("task_1", agent_name="demo") as trace:
        trace.record(StepType.TOOL_CALL, name="search_code", input={"query": "auth"})
        trace.record(
            StepType.TOOL_RESULT,
            name="search_code",
            output={"files": ["auth.py"]},
            latency_ms=12.0,
        )
        trace.record(
            StepType.LLM_CALL,
            name="planner",
            input_tokens=20,
            output_tokens=5,
            tokens=25,
            model="gpt-4o-mini",
        )
        trace.finish(status="success", final_answer="ok")

    assert trace.status == "success"
    assert trace.tool_names() == ["search_code"]
    assert trace.total_tokens == 25
    assert trace.input_tokens == 20
    assert trace.model == "gpt-4o-mini"
    assert trace.latency_ms >= 0
    assert get_current_is_cleared()


def get_current_is_cleared() -> bool:
    from agenteval import get_current_trace

    return get_current_trace() is None


def test_trace_context_captures_exceptions() -> None:
    tracer = Tracer()
    try:
        with tracer.start_trace("task_2", agent_name="demo") as trace:
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert trace.status == "error"
    assert trace.steps[-1].type is StepType.ERROR
