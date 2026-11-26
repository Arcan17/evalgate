"""`evalgate.yaml`: agent, case paths, repetitions, thresholds, outputs (see contracts/config-format.md)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ._yaml import LDict, load_marked
from .errors import ConfigError
from .model import Thresholds

AGENT_TYPES = ("python", "http", "command")
AGENT_FIELDS = {"python": {"target"}, "http": {"url"}, "command": {"argv"}}
TOP_KEYS = {"agent", "cases", "repetitions", "thresholds", "output"}
THRESHOLD_KEYS = {
    "max_pass_rate_drop", "critical_must_not_regress", "max_cost_increase_pct",
    "max_latency_increase_pct", "latency_abs_floor_ms",
}


@dataclass
class AgentConfig:
    type: str
    target: str | None = None
    url: str | None = None
    argv: list[str] | None = None
    timeout_s: float = 30
    base_dir: Path = field(default_factory=Path.cwd)

    def as_adapter_dict(self) -> dict[str, Any]:
        return {"type": self.type, "target": self.target, "url": self.url, "argv": self.argv, "timeout_s": self.timeout_s}


@dataclass
class Config:
    agent: AgentConfig
    case_paths: list[Path]
    repetitions: int = 1
    thresholds: Thresholds = field(default_factory=Thresholds)
    results_path: Path = Path("evalgate-results.json")
    store_output: bool = True
    path: Path | None = None


def _num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def load_config(path: Path | str) -> Config:
    path = Path(path)
    file = str(path)
    data = load_marked(path)
    base = path.resolve().parent if not path.is_absolute() else path.parent

    def err(msg: str, node: LDict, key: str | None = None) -> ConfigError:
        line = node.key_lines.get(key, node.line) if key else node.line
        return ConfigError(msg, file, line)

    if not isinstance(data, LDict):
        raise ConfigError("top level must be a mapping", file, 1)
    for key in data:
        if key not in TOP_KEYS:
            raise err(f"unknown key {key!r}", data, key)
    if "agent" not in data:
        raise ConfigError("agent is required", file, data.line)
    if "cases" not in data:
        raise ConfigError("cases is required", file, data.line)

    a = data["agent"]
    if not isinstance(a, LDict):
        raise err("agent must be a mapping", data, "agent")
    for key in a:
        if key not in {"type", "target", "url", "argv", "timeout_s"}:
            raise err(f"unknown key {key!r}", a, key)
    atype = a.get("type")
    if atype not in AGENT_TYPES:
        raise err(f"agent.type must be one of {', '.join(AGENT_TYPES)}", a, "type")
    for fld in ("target", "url", "argv"):
        if fld in a and fld not in AGENT_FIELDS[atype]:
            raise err(f"agent.{fld} does not apply to agent type {atype!r}", a, fld)
    if atype == "python" and not (isinstance(a.get("target"), str) and ":" in a["target"]):
        raise err("agent.target is required (format 'package.module:function')", a, "target" if "target" in a else "type")
    if atype == "http" and not isinstance(a.get("url"), str):
        raise err("agent.url is required", a, "url" if "url" in a else "type")
    argv = a.get("argv")
    if atype == "command" and not (isinstance(argv, list) and argv and all(isinstance(x, str) for x in argv)):
        raise err("agent.argv must be a non-empty list of strings", a, "argv" if "argv" in a else "type")
    timeout = a.get("timeout_s", 30)
    if not _num(timeout) or timeout <= 0:
        raise err("agent.timeout_s must be > 0", a, "timeout_s")
    agent = AgentConfig(atype, a.get("target"), a.get("url"), list(a["argv"]) if "argv" in a else None, timeout, base)

    cases = data["cases"]
    if isinstance(cases, str):
        cases = [cases]
    if not isinstance(cases, list) or not cases or not all(isinstance(x, str) for x in cases):
        raise err("cases must be a non-empty list of paths", data, "cases")

    reps = data.get("repetitions", 1)
    if not isinstance(reps, int) or isinstance(reps, bool) or reps < 1:
        raise err("repetitions must be >= 1", data, "repetitions")

    th = Thresholds()
    t = data.get("thresholds")
    if t is not None:
        if not isinstance(t, LDict):
            raise err("thresholds must be a mapping", data, "thresholds")
        for key, val in t.items():
            if key not in THRESHOLD_KEYS:
                raise err(f"unknown key {key!r}", t, key)
            if key == "critical_must_not_regress":
                if not isinstance(val, bool):
                    raise err(f"thresholds.{key} must be true or false", t, key)
            elif not _num(val) or val < 0:
                raise err(f"thresholds.{key} must be >= 0", t, key)
            elif key == "max_pass_rate_drop" and val > 1:
                raise err("thresholds.max_pass_rate_drop must be between 0 and 1", t, key)
            setattr(th, key, val)

    results, store = Path("evalgate-results.json"), True
    o = data.get("output")
    if o is not None:
        if not isinstance(o, LDict):
            raise err("output must be a mapping", data, "output")
        for key, val in o.items():
            if key == "results" and isinstance(val, str):
                results = Path(val)
            elif key == "store_output" and isinstance(val, bool):
                store = val
            else:
                raise err(f"unknown or invalid key {key!r}", o, key)

    return Config(
        agent=agent,
        case_paths=[base / c for c in cases],
        repetitions=reps,
        thresholds=th,
        results_path=base / results,
        store_output=store,
        path=path,
    )
