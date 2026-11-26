"""YAML loading that keeps line numbers (so every error can say `file:line`) and rejects duplicate keys."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .errors import CaseError


class LDict(dict):
    line: int = 0
    key_lines: dict


class LList(list):
    line: int = 0
    item_lines: list


def _build(loader: yaml.SafeLoader, node: yaml.Node, file: str) -> Any:
    if isinstance(node, yaml.MappingNode):
        d = LDict()
        d.line, d.key_lines = node.start_mark.line + 1, {}
        for knode, vnode in node.value:
            key = loader.construct_object(knode, deep=True)
            line = knode.start_mark.line + 1
            if key in d:
                raise CaseError(f"duplicate key {key!r}", file, line)
            d[key] = _build(loader, vnode, file)
            d.key_lines[key] = line
        return d
    if isinstance(node, yaml.SequenceNode):
        items = [_build(loader, n, file) for n in node.value]
        lst = LList(items)
        lst.line, lst.item_lines = node.start_mark.line + 1, [n.start_mark.line + 1 for n in node.value]
        return lst
    return loader.construct_object(node, deep=True)


def load_marked(path: Path | str) -> Any:
    file = str(path)
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise CaseError(f"cannot read file: {exc.strerror or exc}", file) from exc
    loader = yaml.SafeLoader(text)
    try:
        node = loader.get_single_node()
        if node is None:
            raise CaseError("file is empty", file, 1)
        return _build(loader, node, file)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        raise CaseError(f"invalid YAML: {getattr(exc, 'problem', exc)}", file, mark.line + 1 if mark else None) from exc
    finally:
        loader.dispose()
