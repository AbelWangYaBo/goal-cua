from goalcua.telemetry import Telemetry


def test_telemetry_creates_span_and_event():
    telemetry = Telemetry(exporter_type="memory")
    with telemetry.span("goalcua.test", {"goal.id": "g-1"}) as span:
        telemetry.add_event("goalcua.observation", {"app": "FixtureApp"})
    telemetry.provider.force_flush()
    spans = telemetry.exporter.get_finished_spans()
    assert spans[0].name == "goalcua.test"
    assert spans[0].attributes["goal.id"] == "g-1"
    assert spans[0].events[0].name == "goalcua.observation"


def test_telemetry_extracts_remote_traceparent():
    telemetry = Telemetry(exporter_type="memory")
    traceparent = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    with telemetry.span("child", parent_traceparent=traceparent):
        pass
    telemetry.provider.force_flush()
    span = telemetry.exporter.get_finished_spans()[0]
    assert span.context.trace_id == int("4bf92f3577b34da6a3ce929d0e0e4736", 16)
