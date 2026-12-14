"""Guards against log calls that only fail, or lose data, when the line runs.

`logging.makeRecord` raises KeyError if `extra=` carries a reserved LogRecord
attribute, and the formatter drops keys that clash with its own fields.
"""
import ast
import logging
import pathlib

import pytest

from app.core.logging.formatter import FORMATTER_FIELDS, RECORD_ATTRS

SRC = pathlib.Path(__file__).resolve().parents[3] / "src"


def _extra_keys():
    """Yields (file, lineno, key) for every literal key passed to `extra=`."""
    for path in SRC.rglob("*.py"):
        if "__pycache__" in str(path):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and node.keywords):
                continue
            for kw in node.keywords:
                if kw.arg != "extra" or not isinstance(kw.value, ast.Dict):
                    continue
                for key in kw.value.keys:
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        yield path.relative_to(SRC), node.lineno, key.value


def test_no_log_extra_collides_with_a_reserved_or_formatter_field():
    clashes = [
        f"{path}:{lineno} -> {key!r}"
        for path, lineno, key in _extra_keys()
        if key in RECORD_ATTRS or key in FORMATTER_FIELDS
    ]
    assert not clashes, "log extras collide with reserved names: " + ", ".join(clashes)


def test_no_log_extra_is_nested_under_an_extra_key():
    nested = [f"{path}:{lineno}" for path, lineno, key in _extra_keys() if key == "extra"]
    assert not nested, "pass the fields directly as extra={...}: " + ", ".join(nested)


def test_the_guard_covers_the_names_that_bit_us():
    assert {"filename", "lineno", "module", "name", "args"} <= RECORD_ATTRS


@pytest.mark.parametrize("bad_key", ["filename", "lineno", "module"])
def test_logging_rejects_reserved_keys(bad_key):
    with pytest.raises(KeyError):
        logging.getLogger("probe").makeRecord(
            "probe", logging.INFO, "f", 1, "msg", None, None, extra={bad_key: "x"}
        )
