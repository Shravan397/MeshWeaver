"""Validated, bounded workload catalog for trusted dashboard submissions."""

from __future__ import annotations

import inspect
import math
from typing import Any

_SIGNATURES = {
    "sum_numbers": ("numbers",),
    "matrix_multiply": ("left", "right"),
    "bounded_compute": ("start", "end"),
    "factorial": ("number",),
    "primes_up_to": ("limit",),
    "fibonacci": ("n",),
    "data_processing": ("values", "operation"),
    "batch_compute": ("items", "operation"),
}

_WORKLOADS = [
    {
        "name": "matrix_multiply",
        "task_type": "matrix_multiply",
        "label": "Matrix multiplication",
        "description": "Multiply compatible matrices of at most 32 x 32.",
        "arguments": ["left", "right"],
        "example_args": [],
        "example_kwargs": {
            "left": [[1, 2], [3, 4]],
            "right": [[5, 6], [7, 8]],
        },
    },
    {
        "name": "primes_up_to",
        "task_type": "primes_up_to",
        "label": "Prime sieve",
        "description": "Find primes up to 100,000 using a bounded sieve.",
        "arguments": ["limit"],
        "example_args": [],
        "example_kwargs": {"limit": 100000},
    },
    {
        "name": "fibonacci",
        "task_type": "fibonacci",
        "label": "Fibonacci computation",
        "description": "Compute the nth Fibonacci number (0 <= n <= 10,000).",
        "arguments": ["n"],
        "example_args": [],
        "example_kwargs": {"n": 250},
    },
    {
        "name": "data_processing",
        "task_type": "data_processing",
        "label": "Data processing",
        "description": (
            "Analyze up to 1,000 finite numeric records "
            "(summary, normalize, or moving_avg)."
        ),
        "arguments": ["values", "operation"],
        "example_args": [],
        "example_kwargs": {
            "values": [12.5, 19.0, 23.5, 18.0, 31.0, 27.5],
            "operation": "summary",
        },
    },
    {
        "name": "bounded_compute",
        "task_type": "bounded_compute",
        "label": "CPU benchmark",
        "description": "Calculate a bounded sum of squares plus n.",
        "arguments": ["start", "end"],
        "example_args": [],
        "example_kwargs": {"start": 0, "end": 100000},
    },
    {
        "name": "batch_compute",
        "task_type": "batch_compute",
        "label": "Batch computation",
        "description": (
            "Process up to 256 numeric items in batch (square, cube, or sqrt)."
        ),
        "arguments": ["items", "operation"],
        "example_args": [],
        "example_kwargs": {
            "items": [2, 4, 6, 8, 10, 12],
            "operation": "square",
        },
    },
    {
        "name": "factorial",
        "task_type": "factorial",
        "label": "Factorial",
        "description": "Calculate the factorial of an integer from 0 to 10,000.",
        "arguments": ["number"],
        "example_args": [1000],
        "example_kwargs": {},
    },
    {
        "name": "sum_numbers",
        "task_type": "sum",
        "label": "Arithmetic sum",
        "description": "Add up to 1,000 finite numbers.",
        "arguments": ["numbers"],
        "example_args": [],
        "example_kwargs": {"numbers": [12, 24, 36]},
    },
]


def public_workloads() -> list[dict[str, Any]]:
    """Return UI-safe workload metadata."""
    return [dict(workload) for workload in _WORKLOADS]


def build_workload_payload(
    name: str,
    args: list[Any],
    kwargs: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    """Validate function-style arguments and map them to an engine task."""
    if not isinstance(name, str) or name not in _SIGNATURES:
        raise ValueError("Unsupported demonstration workload")
    if not isinstance(args, list) or not isinstance(kwargs, dict):
        raise ValueError("args must be a list and kwargs must be an object")

    signature = inspect.Signature(
        inspect.Parameter(parameter, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        for parameter in _SIGNATURES[name]
    )
    try:
        bound = signature.bind(*args, **kwargs)
    except TypeError as exc:
        raise ValueError(str(exc)) from exc

    values = bound.arguments
    if name == "sum_numbers":
        numbers = _validate_number_list(values["numbers"], "numbers", max_len=1000)
        if not math.isfinite(sum(numbers)):
            raise ValueError("The sum must be finite")
        task_type, payload = "sum", {"numbers": numbers}
    elif name == "matrix_multiply":
        left, right = values["left"], values["right"]
        _validate_matrix(left, "left")
        _validate_matrix(right, "right")
        if len(left[0]) != len(right):
            raise ValueError("Matrix dimensions are incompatible for multiplication")
        task_type, payload = "matrix_multiply", {"left": left, "right": right}
    elif name == "bounded_compute":
        start, end = values["start"], values["end"]
        if (
            isinstance(start, bool)
            or not isinstance(start, int)
            or isinstance(end, bool)
            or not isinstance(end, int)
            or start < 0
            or end < start
            or end - start > 100000
        ):
            raise ValueError("'start' and 'end' must be bounded non-negative integers")
        task_type, payload = name, {"start": start, "end": end}
    elif name == "factorial":
        number = values["number"]
        if (
            isinstance(number, bool)
            or not isinstance(number, int)
            or not 0 <= number <= 10000
        ):
            raise ValueError("'number' must be an integer from 0 to 10,000")
        task_type, payload = name, {"number": number}
    elif name == "fibonacci":
        n = values["n"]
        if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 10000:
            raise ValueError("'n' must be an integer from 0 to 10,000")
        task_type, payload = "fibonacci", {"n": n}
    elif name == "data_processing":
        data = _validate_number_list(
            values["values"], "values", max_len=1000, min_len=1
        )
        operation = values["operation"]
        if operation not in {"summary", "normalize", "moving_avg"}:
            raise ValueError(
                "'operation' must be 'summary', 'normalize', or 'moving_avg'"
            )
        task_type, payload = "data_processing", {"values": data, "operation": operation}
    elif name == "batch_compute":
        items = _validate_number_list(values["items"], "items", max_len=256, min_len=1)
        operation = values["operation"]
        if operation not in {"square", "cube", "sqrt"}:
            raise ValueError("'operation' must be 'square', 'cube', or 'sqrt'")
        if operation == "sqrt" and any(item < 0 for item in items):
            raise ValueError("'items' must be non-negative for sqrt")
        task_type, payload = "batch_compute", {"items": items, "operation": operation}
    else:
        limit = values["limit"]
        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or not 2 <= limit <= 100000
        ):
            raise ValueError("'limit' must be an integer from 2 to 100,000")
        task_type, payload = name, {"limit": limit}

    return task_type, payload


def _validate_number_list(
    value: Any,
    name: str,
    *,
    max_len: int,
    min_len: int = 0,
) -> list[int | float]:
    if (
        not isinstance(value, list)
        or len(value) < min_len
        or len(value) > max_len
        or any(
            isinstance(item, bool)
            or not isinstance(item, (int, float))
            or not math.isfinite(item)
            for item in value
        )
    ):
        raise ValueError(
            f"'{name}' must be a list of {min_len} to {max_len} finite numbers"
        )
    return value


def _validate_matrix(value: Any, name: str) -> None:
    if (
        not isinstance(value, list)
        or not 1 <= len(value) <= 32
        or not all(isinstance(row, list) for row in value)
    ):
        raise ValueError(f"'{name}' must be a non-empty matrix with at most 32 rows")
    columns = len(value[0])
    if not 1 <= columns <= 32:
        raise ValueError(f"'{name}' must have between 1 and 32 columns")
    for row in value:
        if len(row) != columns or any(
            isinstance(item, bool)
            or not isinstance(item, (int, float))
            or not math.isfinite(item)
            for item in row
        ):
            raise ValueError(f"'{name}' must be rectangular and contain finite numbers")
