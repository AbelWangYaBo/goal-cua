from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SLSAProvenance:
    builder_id: str
    build_parameters: dict[str, Any] = field(default_factory=dict)
    build_type: str = "https://goalcua.local/buildtypes/canary/v1"
    invocation_id: str = ""
    started_on: str = ""
    finished_on: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "buildDefinition": {
                "buildType": self.build_type,
                "externalParameters": self.build_parameters,
            },
            "runDetails": {
                "builder": {"id": self.builder_id},
                "metadata": {"invocationId": self.invocation_id, "startedOn": self.started_on, "finishedOn": self.finished_on},
            },
        }


class InTotoStatement:
    @staticmethod
    def create(subject_name: str, subject_sha256: str, predicate: SLSAProvenance) -> dict[str, Any]:
        if len(subject_sha256) != 64 or any(char not in "0123456789abcdef" for char in subject_sha256.lower()):
            raise ValueError("subject_sha256 must be a 64-character hex digest")
        return {
            "_type": "https://in-toto.io/Statement/v1",
            "subject": [{"name": subject_name, "digest": {"sha256": subject_sha256}}],
            "predicateType": "https://slsa.dev/provenance/v1",
            "predicate": predicate.to_dict(),
        }
