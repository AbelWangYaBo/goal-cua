from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Iterator

from opentelemetry import trace
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter


class Telemetry:
    def __init__(self, service_name: str = "goalcua", exporter_type: str = "memory", endpoint: str | None = None):
        self.exporter_type = exporter_type
        if exporter_type == "memory":
            self.exporter = InMemorySpanExporter()
            processor = BatchSpanProcessor(self.exporter)
        else:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

            self.exporter = OTLPSpanExporter(endpoint=endpoint or os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:4318/v1/traces"))
            processor = BatchSpanProcessor(self.exporter)
        self.provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
        self.provider.add_span_processor(processor)
        self.tracer = self.provider.get_tracer(service_name)
        self.propagator = TraceContextTextMapPropagator()

    @contextmanager
    def span(self, name: str, attributes: dict[str, Any] | None = None, parent_traceparent: str | None = None) -> Iterator[trace.Span]:
        context = self.propagator.extract({"traceparent": parent_traceparent}) if parent_traceparent else None
        with self.tracer.start_as_current_span(name, attributes=attributes or {}, context=context) as span:
            yield span

    def add_event(self, name: str, attributes: dict[str, Any] | None = None) -> None:
        trace.get_current_span().add_event(name, attributes=attributes or {})

    def traceparent(self) -> str | None:
        context = trace.get_current_span().get_span_context()
        if not context.is_valid:
            return None
        return f"00-{context.trace_id:032x}-{context.span_id:016x}-{context.trace_flags:02x}"

    def inject(self, carrier: dict[str, str]) -> None:
        self.propagator.inject(carrier)

    def shutdown(self) -> None:
        self.provider.shutdown()


class NullTelemetry:
    @contextmanager
    def span(self, name: str, attributes: dict[str, Any] | None = None, parent_traceparent: str | None = None) -> Iterator[None]:
        yield None

    def add_event(self, name: str, attributes: dict[str, Any] | None = None) -> None:
        return None

    def traceparent(self) -> str | None:
        return None

    def shutdown(self) -> None:
        return None
