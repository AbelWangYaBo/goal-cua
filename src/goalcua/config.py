from __future__ import annotations

import tomllib
import os
from urllib.parse import urlparse
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from pathlib import Path
from typing import Any


class DataClass(IntEnum):
    PUBLIC = 0
    INTERNAL = 1
    CONFIDENTIAL = 2
    SECRET = 3


class SecurityLevel(str, Enum):
    PERMISSIVE = 0
    BALANCED = 1
    STRICT = 2
    PARANOID = 3

SECURITY_RANK = {
    SecurityLevel.PERMISSIVE: 0,
    SecurityLevel.BALANCED: 1,
    SecurityLevel.STRICT: 2,
    SecurityLevel.PARANOID: 3,
}


@dataclass
class ModelEndpoint:
    id: str
    base_url: str
    model: str
    api_key_env: str = ""
    trust_level: int = 0
    security_level: SecurityLevel = SecurityLevel.BALANCED
    priority: int = 0
    capabilities: list[str] = field(default_factory=list)
    max_data_class: DataClass = DataClass.PUBLIC
    enabled: bool = True


@dataclass
class NetworkConfig:
    allow: list[str] = field(default_factory=list)
    deny: list[str] = field(default_factory=lambda: ["*"])
    require_tls: bool = True
    follow_redirects: bool = False


@dataclass
class SandboxConfig:
    enabled: bool = True
    allowed_reads: list[str] = field(default_factory=list)
    allowed_writes: list[str] = field(default_factory=list)
    allow_network: bool = False


@dataclass
class ReceiptConfig:
    key_path: str = "~/.goalcua/receipt_key.pem"


@dataclass
class KeyRingConfig:
    directory: str = ".goalcua/keys"


@dataclass
class AnchorConfig:
    type: str = "file"
    path: str = ".goalcua/anchor.jsonl"
    url: str = ""
    allowed_hosts: list[str] = field(default_factory=list)


@dataclass
class SORConfig:
    type: str = "filesystem"
    root: str = "examples/out"


@dataclass
class VMConfig:
    enabled: bool = False
    runner: str = "utm"
    vm_name: str = "goalcua-vm"


@dataclass
class RSIConfig:
    root: str = "runs/rsi"
    allowed_commands: list[str] = field(default_factory=lambda: ["uv", "python", "python3", "pytest"])
    approval_public_key: str = ".goalcua/approval_public.pem"


@dataclass
class KMSConfig:
    provider: str = "local"
    key_id: str = ""
    region: str = ""
    local_key_path: str = ".goalcua/kms_key.bin"
    public_key_path: str = ".goalcua/kms_public.pem"


@dataclass
class TransparencyConfig:
    enabled: bool = False
    url: str = ""


@dataclass
class VMAuditConfig:
    host: str = "127.0.0.1"
    port: int = 2222
    username: str = "goalcua"
    key_path: str = ""


@dataclass
class TelemetryConfig:
    enabled: bool = False
    exporter_type: str = "memory"
    endpoint: str = ""
    service_name: str = "goalcua"


@dataclass
class FrameworkConfig:
    name: str
    platform: str
    security_level: SecurityLevel
    default_priority: str
    models: list[ModelEndpoint]
    network: NetworkConfig
    sandbox: SandboxConfig
    receipts: ReceiptConfig
    keyring: KeyRingConfig
    anchor: AnchorConfig
    sor: SORConfig
    vm: VMConfig
    rsi: RSIConfig
    kms: KMSConfig
    transparency: TransparencyConfig
    vm_audit: VMAuditConfig
    telemetry: TelemetryConfig


@dataclass
class ModelRoute:
    endpoint: ModelEndpoint
    reason: str


def _data_class(value: str) -> DataClass:
    return DataClass[value.upper()]


def _bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a boolean")
    return value


def _int(value: Any, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{name} must be an integer")
    return value


def _strings(value: Any, name: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{name} must be a list of strings")
    return value


def _string(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    return value


def _resolve_path(value: Any, base: Path, name: str) -> str:
    path = Path(_string(value, name)).expanduser()
    return os.path.abspath(path if path.is_absolute() else base / path)


def load_framework_config(path: str | Path) -> FrameworkConfig:
    config_path = Path(path).resolve()
    data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    base = config_path.parent
    framework = data.get("framework", {})
    models = [
        ModelEndpoint(
            id=item["id"],
            base_url=item["base_url"],
            model=item["model"],
            api_key_env=item.get("api_key_env", ""),
            trust_level=_int(item.get("trust_level", 0), "trust_level"),
            security_level=SecurityLevel[item.get("security_level", "balanced").upper()],
            priority=_int(item.get("priority", 0), "priority"),
            capabilities=_strings(item.get("capabilities", []), "capabilities"),
            max_data_class=_data_class(item.get("max_data_class", "public")),
            enabled=_bool(item.get("enabled", True), "enabled"),
        )
        for item in data.get("models", [])
    ]
    ids = [model.id for model in models]
    if len(ids) != len(set(ids)):
        raise ValueError("model ids must be unique")
    for model in models:
        if not 0 <= model.trust_level <= 5:
            raise ValueError(f"invalid trust_level for {model.id}")
        parsed = urlparse(model.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            raise ValueError(f"invalid base_url for {model.id}")
    network = data.get("network", {})
    sandbox = data.get("sandbox", {})
    receipts = data.get("receipts", {})
    keyring = data.get("keyring", {})
    anchor = data.get("anchor", {})
    sor = data.get("sor", {})
    vm = data.get("vm", {})
    rsi = data.get("rsi", {})
    kms = data.get("kms", {})
    transparency = data.get("transparency", {})
    vm_audit = data.get("vm_audit", {})
    telemetry = data.get("telemetry", {})
    telemetry_exporter = _string(telemetry.get("exporter_type", "memory"), "telemetry.exporter_type")
    if telemetry_exporter not in {"memory", "otlp"}:
        raise ValueError("telemetry.exporter_type must be memory or otlp")
    kms_provider = _string(kms.get("provider", "local"), "kms.provider")
    transparency_url = _string(transparency.get("url", ""), "transparency.url")
    vm_port = _int(vm_audit.get("port", 2222), "vm_audit.port")
    vm_key_path = _string(vm_audit.get("key_path", ""), "vm_audit.key_path")
    if kms_provider not in {"local", "aws"}:
        raise ValueError("kms.provider must be local or aws")
    if transparency.get("enabled", False):
        parsed_transparency = urlparse(transparency_url)
        if parsed_transparency.scheme not in {"http", "https"} or not parsed_transparency.hostname or parsed_transparency.username is not None:
            raise ValueError("transparency.url must be a valid HTTP(S) URL without userinfo")
    if not 1 <= vm_port <= 65535:
        raise ValueError("vm_audit.port must be between 1 and 65535")
    anchor_type = _string(anchor.get("type", "file"), "anchor.type")
    sor_type = _string(sor.get("type", "filesystem"), "sor.type")
    vm_runner = _string(vm.get("runner", "utm"), "vm.runner")
    if anchor_type not in {"file", "https"}:
        raise ValueError("anchor.type must be file or https")
    if sor_type not in {"filesystem", "sqlite"}:
        raise ValueError("sor.type must be filesystem or sqlite")
    if vm_runner != "utm":
        raise ValueError("vm.runner must be utm")
    return FrameworkConfig(
        name=framework.get("name", "GoalCUA"),
        platform=framework.get("platform", "macos"),
        security_level=SecurityLevel[framework.get("security_level", "balanced").upper()],
        default_priority=framework.get("default_priority", "trust"),
        models=models,
        network=NetworkConfig(
            allow=_strings(network.get("allow", []), "network.allow"),
            deny=_strings(network.get("deny", ["*"]), "network.deny"),
            require_tls=_bool(network.get("require_tls", True), "network.require_tls"),
            follow_redirects=_bool(network.get("follow_redirects", False), "network.follow_redirects"),
        ),
        sandbox=SandboxConfig(
            enabled=_bool(sandbox.get("enabled", True), "sandbox.enabled"),
            allowed_reads=_strings(sandbox.get("allowed_reads", []), "sandbox.allowed_reads"),
            allowed_writes=_strings(sandbox.get("allowed_writes", []), "sandbox.allowed_writes"),
            allow_network=_bool(sandbox.get("allow_network", False), "sandbox.allow_network"),
        ),
        receipts=ReceiptConfig(key_path=_resolve_path(receipts.get("key_path", "~/.goalcua/receipt_key.pem"), base, "receipts.key_path")),
        keyring=KeyRingConfig(directory=_resolve_path(keyring.get("directory", ".goalcua/keys"), base, "keyring.directory")),
        anchor=AnchorConfig(
            type=anchor_type,
            path=_resolve_path(anchor.get("path", ".goalcua/anchor.jsonl"), base, "anchor.path"),
            url=_string(anchor.get("url", ""), "anchor.url"),
            allowed_hosts=_strings(anchor.get("allowed_hosts", []), "anchor.allowed_hosts"),
        ),
        sor=SORConfig(type=sor_type, root=_resolve_path(sor.get("root", "examples/out"), base, "sor.root")),
        vm=VMConfig(
            enabled=_bool(vm.get("enabled", False), "vm.enabled"),
            runner=vm_runner,
            vm_name=_string(vm.get("vm_name", "goalcua-vm"), "vm.vm_name"),
        ),
        rsi=RSIConfig(
            root=_resolve_path(rsi.get("root", "runs/rsi"), base, "rsi.root"),
            allowed_commands=_strings(rsi.get("allowed_commands", ["uv", "python", "python3", "pytest"]), "rsi.allowed_commands"),
            approval_public_key=_resolve_path(rsi.get("approval_public_key", ".goalcua/approval_public.pem"), base, "rsi.approval_public_key"),
        ),
        kms=KMSConfig(
            provider=kms_provider,
            key_id=_string(kms.get("key_id", ""), "kms.key_id"),
            region=_string(kms.get("region", ""), "kms.region"),
            local_key_path=_resolve_path(kms.get("local_key_path", ".goalcua/kms_key.bin"), base, "kms.local_key_path"),
            public_key_path=_resolve_path(kms.get("public_key_path", ".goalcua/kms_public.pem"), base, "kms.public_key_path"),
        ),
        transparency=TransparencyConfig(
            enabled=_bool(transparency.get("enabled", False), "transparency.enabled"),
            url=transparency_url,
        ),
        vm_audit=VMAuditConfig(
            host=_string(vm_audit.get("host", "127.0.0.1"), "vm_audit.host"),
            port=vm_port,
            username=_string(vm_audit.get("username", "goalcua"), "vm_audit.username"),
            key_path=_resolve_path(vm_key_path, base, "vm_audit.key_path") if vm_key_path else "",
        ),
        telemetry=TelemetryConfig(
            enabled=_bool(telemetry.get("enabled", False), "telemetry.enabled"),
            exporter_type=telemetry_exporter,
            endpoint=_string(telemetry.get("endpoint", ""), "telemetry.endpoint"),
            service_name=_string(telemetry.get("service_name", "goalcua"), "telemetry.service_name"),
        ),
    )


class ModelRouter:
    def __init__(self, config: FrameworkConfig):
        self.config = config

    def route(
        self,
        *,
        capabilities: list[str],
        min_trust: int = 0,
        data_class: DataClass = DataClass.PUBLIC,
        priority: str | None = None,
        min_security: SecurityLevel | None = None,
    ) -> ModelRoute:
        security_floor = (
            min_security
            if min_security is not None and SECURITY_RANK[min_security] > SECURITY_RANK[self.config.security_level]
            else self.config.security_level
        )
        candidates = [
            model
            for model in self.config.models
            if model.enabled
            and set(capabilities).issubset(model.capabilities)
            and model.trust_level >= min_trust
            and model.max_data_class >= data_class
            and SECURITY_RANK[model.security_level] >= SECURITY_RANK[security_floor]
        ]
        if not candidates:
            raise ValueError("no model endpoint satisfies capability, trust and data-class requirements")
        mode = priority or self.config.default_priority
        if mode not in {"trust", "latency", "cost"}:
            raise ValueError(f"unknown routing priority: {mode}")
        if mode == "latency":
            candidates.sort(key=lambda item: (-item.priority, -item.trust_level))
        elif mode == "cost":
            candidates.sort(key=lambda item: (item.priority, -item.trust_level))
        else:
            candidates.sort(key=lambda item: (-item.trust_level, -item.priority))
        return ModelRoute(candidates[0], f"selected by {mode} policy")
