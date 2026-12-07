
import asyncio

import pytest

from meshweaver.tasks.executor import execute_serialized_task
from meshweaver.tasks.serializer import (
    deserialize_result,
    generate_task_hash,
    serialize_task,
)


def add(a, b):
    return a + b


def raise_error():
    raise ValueError("Task execution failed")


async def async_add(a, b):
    return a + b


def test_execute_serialized_task_success():
    serialized = serialize_task(add, 10, 20)
    task_hash = generate_task_hash(serialized)

    result_bytes = asyncio.run(
        execute_serialized_task(serialized, task_hash)
    )
    result = deserialize_result(result_bytes)

    assert result["status"] == "COMPLETED"
    assert result["result"] == 30


def test_execute_serialized_task_async_function():
    serialized = serialize_task(async_add, 5, 15)
    task_hash = generate_task_hash(serialized)

    result_bytes = asyncio.run(
        execute_serialized_task(serialized, task_hash)
    )
    result = deserialize_result(result_bytes)

    assert result["status"] == "COMPLETED"
    assert result["result"] == 20


def test_execute_serialized_task_execution_error():
    serialized = serialize_task(raise_error)
    task_hash = generate_task_hash(serialized)

    result_bytes = asyncio.run(
        execute_serialized_task(serialized, task_hash)
    )
    result = deserialize_result(result_bytes)

    assert result["status"] == "FAILED"
    assert result["error"] == "Task execution failed"


def test_execute_serialized_task_hash_mismatch():
    serialized = serialize_task(add, 10, 20)

    with pytest.raises(ValueError, match="Task hash verification failed"):
        asyncio.run(
            execute_serialized_task(serialized, "incorrect_hash")
        )


def test_execute_serialized_task_invalid_payload():
    serialized = b"invalid serialized data"
    task_hash = generate_task_hash(serialized)

    with pytest.raises(ValueError, match="Invalid or malformed"):
        asyncio.run(
            execute_serialized_task(serialized, task_hash)
        )
