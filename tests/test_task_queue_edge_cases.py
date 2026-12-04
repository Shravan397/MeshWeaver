"""Edge-case tests for the asynchronous task queue."""

import asyncio

import pytest

from meshweaver.tasks.queue import TaskQueue
from meshweaver.tasks.task import Task, TaskStatus


def test_enqueue_rejects_invalid_input() -> None:
    async def run_test() -> None:
        queue = TaskQueue()

        with pytest.raises(TypeError):
            await queue.enqueue("invalid task")  # type: ignore[arg-type]

        assert queue.size() == 0

    asyncio.run(run_test())


def test_enqueue_rejects_none() -> None:
    async def run_test() -> None:
        queue = TaskQueue()

        with pytest.raises(TypeError):
            await queue.enqueue(None)  # type: ignore[arg-type]

        assert queue.size() == 0

    asyncio.run(run_test())


def test_duplicate_task_is_rejected() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task = Task("compute", {"value": 10})

        await queue.enqueue(task)

        with pytest.raises(ValueError):
            await queue.enqueue(task)

        assert queue.size() == 1

    asyncio.run(run_test())


def test_duplicate_task_after_dequeue_is_rejected() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task = Task("compute", {"value": 10})

        await queue.enqueue(task)
        await queue.dequeue()

        with pytest.raises(ValueError):
            await queue.enqueue(task)

        assert queue.size() == 0

    asyncio.run(run_test())


def test_queue_size_after_multiple_operations() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task_one = Task("first", {})
        task_two = Task("second", {})
        task_three = Task("third", {})

        await queue.enqueue(task_one)
        await queue.enqueue(task_two)
        assert queue.size() == 2

        await queue.enqueue(task_three)
        assert queue.size() == 3

        await queue.dequeue()
        assert queue.size() == 2

        await queue.dequeue()
        assert queue.size() == 1

    asyncio.run(run_test())


def test_invalid_input_does_not_corrupt_existing_tasks() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        valid_task = Task("compute", {"value": 10})

        await queue.enqueue(valid_task)

        with pytest.raises(TypeError):
            await queue.enqueue("invalid")  # type: ignore[arg-type]

        assert queue.size() == 1
        assert queue.get_task(valid_task.task_id) is valid_task

    asyncio.run(run_test())


def test_completed_task_remains_retrievable() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task = Task("compute", {"value": 10})

        await queue.enqueue(task)
        task.update_status(TaskStatus.RUNNING)
        task.update_status(TaskStatus.COMPLETED)

        await queue.dequeue()

        assert task.status == TaskStatus.COMPLETED
        assert queue.get_task(task.task_id) is task

    asyncio.run(run_test())

def test_queue_instances_do_not_share_state() -> None:
    async def run_test() -> None:
        queue_one = TaskQueue()
        queue_two = TaskQueue()
        task = Task("compute", {"value": 10})

        await queue_one.enqueue(task)

        assert queue_one.size() == 1
        assert queue_two.size() == 0
        assert queue_two.get_task(task.task_id) is None

    asyncio.run(run_test())

def test_enqueue_rejects_empty_task_id() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task = Task("compute", {"value": 10})
        task.task_id = ""

        try:
            await queue.enqueue(task)
        except ValueError:
            pass
        else:
            raise AssertionError("Empty task ID should be rejected")

        assert queue.size() == 0

    asyncio.run(run_test())

def test_concurrent_enqueue_and_dequeue_preserve_tasks() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        tasks = [
            Task("compute", {"value": number})
            for number in range(20)
        ]

        await asyncio.gather(
            *(queue.enqueue(task) for task in tasks)
        )

        assert queue.size() == 20

        results = await asyncio.gather(
            *(queue.dequeue() for _ in tasks)
        )

        returned_ids = [
            task.task_id for task in results if task is not None
        ]

        assert len(returned_ids) == 20
        assert len(set(returned_ids)) == 20
        assert set(returned_ids) == {
            task.task_id for task in tasks
        }
        assert queue.size() == 0

    asyncio.run(run_test())


def test_requeue_dequeued_pending_task() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task = Task("compute", {"value": 10})

        await queue.enqueue(task)
        dequeued = await queue.dequeue()

        assert dequeued is task
        assert await queue.requeue_existing(task) is True
        assert queue.size() == 1
        assert await queue.dequeue() is task

    asyncio.run(run_test())

def test_requeue_rejects_unregistered_task() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task = Task("compute", {"value": 10})

        with pytest.raises(ValueError):
            await queue.requeue_existing(task)

        assert queue.size() == 0

    asyncio.run(run_test())


def test_requeue_prevents_duplicate_entries() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task = Task("compute", {"value": 10})

        await queue.enqueue(task)
        await queue.dequeue()

        assert await queue.requeue_existing(task) is True
        assert await queue.requeue_existing(task) is False
        assert queue.size() == 1

    asyncio.run(run_test())


def test_requeue_rejects_non_pending_task() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task = Task("compute", {"value": 10})

        await queue.enqueue(task)
        await queue.dequeue()

        task.update_status(TaskStatus.RUNNING)

        with pytest.raises(ValueError):
            await queue.requeue_existing(task)

        assert queue.size() == 0

    asyncio.run(run_test())


def test_concurrent_requeue_prevents_duplicate_entries() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task = Task("compute", {"value": 10})

        await queue.enqueue(task)
        await queue.dequeue()

        results = await asyncio.gather(
            queue.requeue_existing(task),
            queue.requeue_existing(task),
        )

        assert results.count(True) == 1
        assert results.count(False) == 1
        assert queue.size() == 1

        assert await queue.dequeue() is task
        assert await queue.dequeue() is None

    asyncio.run(run_test())


def test_concurrent_duplicate_enqueue_allows_only_one_success() -> None:
    async def run_test() -> None:
        queue = TaskQueue()
        task_one = Task("compute", {"value": 10})
        task_two = Task("compute", {"value": 20})
        task_two.task_id = task_one.task_id

        results = await asyncio.gather(
            queue.enqueue(task_one),
            queue.enqueue(task_two),
            return_exceptions=True,
        )

        assert sum(result is None for result in results) == 1
        assert sum(isinstance(result, ValueError) for result in results) == 1
        assert queue.size() == 1

    asyncio.run(run_test())

