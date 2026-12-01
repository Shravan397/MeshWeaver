"""Asynchronous task queue and task lookup."""

import asyncio

from meshweaver.tasks.task import Task, TaskStatus


class TaskQueue:
    """Store tasks and provide asynchronous queue operations."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[Task] = asyncio.Queue()
        self._tasks: dict[str, Task] = {}
        self._queued_ids: set[str] = set()

    async def enqueue(self, task: Task) -> None:
        """Add a new task to the pending queue."""
        if not isinstance(task, Task):
            raise TypeError("Only Task instances can be enqueued")
    
        if not isinstance(task.task_id, str) or not task.task_id.strip():
            raise ValueError("Task ID must be a non-empty string")

        if not isinstance(task.task_id, str) or not task.task_id.strip():
            raise ValueError("Task ID must be a non-empty string")

        if task.task_id in self._tasks:
            raise ValueError(f"Task already exists: {task.task_id}")

        if task.status != TaskStatus.PENDING:
            raise ValueError("Only PENDING tasks can be enqueued")

        self._tasks[task.task_id] = task
        self._queued_ids.add(task.task_id)
        await self._queue.put(task)

    async def requeue_existing(self, task: Task) -> bool:
        """Requeue a previously stored task without creating a duplicate."""
        if not isinstance(task, Task):
            raise TypeError("Only Task instances can be requeued")

        stored_task = self._tasks.get(task.task_id)
        if stored_task is not task:
            raise ValueError("Task is not registered in this queue")

        if task.status != TaskStatus.PENDING:
            raise ValueError("Only PENDING tasks can be requeued")

        if task.task_id in self._queued_ids:
            return False

        self._queued_ids.add(task.task_id)
        await self._queue.put(task)
        return True

    async def dequeue(self) -> Task | None:
        """Return the next task, or None if the queue is empty."""
        try:
            task = self._queue.get_nowait()
        except asyncio.QueueEmpty:
            return None

        self._queued_ids.discard(task.task_id)
        return task

    def get_task(self, task_id: str) -> Task | None:
        """Retrieve a task by its unique ID."""
        return self._tasks.get(task_id)

    def size(self) -> int:
        """Return the number of tasks currently pending in the queue."""
        return self._queue.qsize()