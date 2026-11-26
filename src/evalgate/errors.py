"""Typed errors. Anything that derives from EvalGateError maps to exit code 2 (usage/validation)."""
from __future__ import annotations


class EvalGateError(Exception):
    """Base class: the CLI prints `error: ...` and exits with code 2."""


class CaseError(EvalGateError):
    """A case (or config) file is invalid. Carries file and line when known."""

    def __init__(self, message: str, file: str | None = None, line: int | None = None):
        self.message, self.file, self.line = message, file, line
        super().__init__(self._format())

    def _format(self) -> str:
        if self.file and self.line:
            return f"{self.file}:{self.line}: {self.message}"
        if self.file:
            return f"{self.file}: {self.message}"
        return self.message


class ConfigError(CaseError):
    """evalgate.yaml is invalid."""


class AdapterError(EvalGateError):
    """The agent could not be invoked or returned something unusable."""


class AdapterTimeout(AdapterError):
    """The agent did not answer within the time limit."""


class BaselineError(EvalGateError):
    """Baseline missing, unreadable, of an unknown format, or not updatable."""


class UsageError(EvalGateError):
    """Wrong command-line usage."""
