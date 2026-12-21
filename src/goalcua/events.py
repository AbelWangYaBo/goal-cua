from __future__ import annotations

import uuid
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class CloudEvent:
    source: str
    type: str
    data: dict[str, Any]
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    time: str | None = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    specversion: str = "1.0"
    datacontenttype: str = "application/json"
    traceparent: str | None = None
    subject: str | None = None
    dataschema: str | None = None
    extensions: dict[str, Any] = field(default_factory=dict)

    _CORE_FIELDS = {"specversion", "id", "source", "type", "time", "datacontenttype", "data", "subject", "dataschema", "traceparent"}

    def __post_init__(self) -> None:
        if any(not isinstance(value, str) or not value for value in (self.specversion, self.id, self.source, self.type)):
            raise ValueError("unsupported or incomplete CloudEvent")
        if self.specversion != "1.0":
            raise ValueError("unsupported CloudEvent version")
        if any(key in self._CORE_FIELDS for key in self.extensions):
            raise ValueError("extensions cannot override core CloudEvent fields")
        if self.time is not None:
            if not isinstance(self.time, str):
                raise ValueError("CloudEvent time must be an RFC3339 string")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", self.time):
                raise ValueError("CloudEvent time must be RFC3339")
            try:
                datetime.fromisoformat(self.time.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("invalid CloudEvent time") from exc

    @classmethod
    def create(cls, source: str, type: str, data: dict[str, Any], traceparent: str | None = None) -> "CloudEvent":
        return cls(source=source, type=type, data=data, traceparent=traceparent)

    def to_dict(self) -> dict[str, Any]:
        event = {
            "specversion": self.specversion,
            "id": self.id,
            "source": self.source,
            "type": self.type,
            "datacontenttype": self.datacontenttype,
            "data": self.data,
        }
        if self.traceparent:
            event["traceparent"] = self.traceparent
        if self.time:
            event["time"] = self.time
        if self.subject:
            event["subject"] = self.subject
        if self.dataschema:
            event["dataschema"] = self.dataschema
        event.update(self.extensions)
        return event

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "CloudEvent":
        required = {"specversion", "id", "source", "type"}
        if not required.issubset(value):
            raise ValueError("invalid CloudEvent")
        if value["specversion"] != "1.0" or not value.get("id") or not value["source"] or not value["type"]:
            raise ValueError("unsupported or incomplete CloudEvent")
        time_value = value.get("time")
        if time_value:
            if not isinstance(time_value, str):
                raise ValueError("CloudEvent time must be an RFC3339 string")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", time_value):
                raise ValueError("CloudEvent time must be RFC3339")
            try:
                datetime.fromisoformat(time_value.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError("invalid CloudEvent time") from exc
        known = {"specversion", "id", "source", "type", "time", "datacontenttype", "data", "traceparent", "subject", "dataschema"}
        return cls(
            source=value["source"],
            type=value["type"],
            data=value.get("data", {}),
            id=value["id"],
            time=time_value,
            specversion=value["specversion"],
            datacontenttype=value.get("datacontenttype", "application/json"),
            traceparent=value.get("traceparent"),
            subject=value.get("subject"),
            dataschema=value.get("dataschema"),
            extensions={key: item for key, item in value.items() if key not in known},
        )
