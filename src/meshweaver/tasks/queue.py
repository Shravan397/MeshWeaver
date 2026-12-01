
"""Asynchronous task queue and task lookup."""

import asyncio

from meshweaver.tasks.task import Task


class TaskQueue:
    """Store tasks and provide asynchronous queue operations."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[Task] = asyncio.Queue()
        self._tasks: dict[str, Task] = {}
        self._lock = asyncio.Lock()

    async def enqueue(self, task: Task) -> None:
        """Add a task to the pending queue safely."""
        if not isinstance(task, Task):
            raise TypeError("Only Task instances can be enqueued")

        task_id = task.task_id

        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("Task ID must be a non-empty string")

        async with self._lock:
            if task_id in self._tasks:
                raise ValueError(f"Task already exists: {task_id}")

            self._tasks[task_id] = task

            try:
                self._queue.put_nowait(task)
            except Exception:
                self._tasks.pop(task_id, None)
                raise

    async def dequeue(self) -> Task | None:
        """Return the oldest pending task, or None if empty."""
        async with self._lock:
            try:
                return self._queue.get_nowait()
            except asyncio.QueueEmpty:
                return None

    def get_task(self, task_id: str) -> Task | None:
        """Retrieve a task by its unique ID."""
        if not isinstance(task_id, str) or not task_id.strip():
            return None

        return self._tasks.get(task_id)

    def size(self) -> int:
        """Return the number of tasks waiting for execution."""
        return self._queue.qsize()
