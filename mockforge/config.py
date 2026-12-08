"""Load and validate MockForge configuration files (JSON)."""
from __future__ import annotations
import json
from dataclasses import dataclass, field
from pathlib import Path

class ConfigError(ValueError):
    pass

@dataclass
class Route:
    method: str
    path: str
    status: int = 200
    body: object = None
    headers: dict = field(default_factory=dict)
    delay_ms: int = 0
    fail_rate: float = 0.0  # 0.0-1.0 chaos: probability of returning `fail_status`
    fail_status: int = 500
    match_body: dict | None = None  # require these JSON keys/values in request body

    def __post_init__(self):
        self.method = self.method.upper()
        if not self.path.startswith("/"):
            raise ConfigError(f"route path must start with '/': {self.path!r}")
        if not 100 <= int(self.status) <= 599:
            raise ConfigError(f"invalid status {self.status} for {self.path}")
        if not 0.0 <= float(self.fail_rate) <= 1.0:
            raise ConfigError(f"fail_rate must be 0..1 for {self.path}")

@dataclass
class Config:
    name: str = "mockforge"
    port: int = 8080
    host: str = "127.0.0.1"
    routes: list = field(default_factory=list)
    cors: bool = True

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        if not isinstance(data, dict):
            raise ConfigError("config root must be a JSON object")
        routes = []
        for i, raw in enumerate(data.get("routes", [])):
            try:
                routes.append(Route(**{k: raw[k] for k in raw if k in Route.__dataclass_fields__}))
            except TypeError as exc:
                raise ConfigError(f"route #{i}: {exc}") from exc
        return cls(name=data.get("name", "mockforge"), port=int(data.get("port", 8080)),
                   host=data.get("host", "127.0.0.1"), routes=routes, cors=bool(data.get("cors", True)))

    @classmethod
    def load(cls, path: str | Path) -> "Config":
        p = Path(path)
        if not p.exists():
            raise ConfigError(f"config file not found: {p}")
        try:
            return cls.from_dict(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"invalid JSON in {p}: {exc}") from exc

    def to_dict(self) -> dict:
        return {"name": self.name, "port": self.port, "host": self.host, "cors": self.cors,
                "routes": [r.__dict__ for r in self.routes]}
