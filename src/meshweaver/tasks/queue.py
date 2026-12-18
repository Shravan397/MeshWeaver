"""Asynchronous task queue and task lookup."""

import asyncio

from meshweaver.tasks.task import Task, TaskStatus


class TaskQueue:
    """Store tasks and provide asynchronous queue operations."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[Task] = asyncio.Queue()
        self._tasks: dict[str, Task] = {}
        self._queued_ids: set[str] = set()
        self._lock = asyncio.Lock()

    async def enqueue(self, task: Task) -> None:
        """Add a new task to the pending queue safely."""
        if not isinstance(task, Task):
            raise TypeError("Only Task instances can be enqueued")

        task_id = task.task_id

        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("Task ID must be a non-empty string")

        if task.status != TaskStatus.PENDING:
            raise ValueError("Only PENDING tasks can be enqueued")

        async with self._lock:
            if task_id in self._tasks:
                raise ValueError(f"Task already exists: {task_id}")

            self._tasks[task_id] = task
            self._queued_ids.add(task_id)

            try:
                self._queue.put_nowait(task)
            except Exception:
                self._tasks.pop(task_id, None)
                self._queued_ids.discard(task_id)
                raise

    async def requeue_existing(self, task: Task) -> bool:
        """Requeue a previously stored task without creating a duplicate."""
        if not isinstance(task, Task):
            raise TypeError("Only Task instances can be requeued")

        async with self._lock:
            stored_task = self._tasks.get(task.task_id)
            if stored_task is not task:
                raise ValueError("Task is not registered in this queue")

            if task.status != TaskStatus.PENDING:
                raise ValueError("Only PENDING tasks can be requeued")

            if task.task_id in self._queued_ids:
                return False

            self._queued_ids.add(task.task_id)

            try:
                self._queue.put_nowait(task)
            except Exception:
                self._queued_ids.discard(task.task_id)
                raise

            return True

    async def dequeue(self) -> Task | None:
        """Return the oldest pending task, or None if empty."""
        async with self._lock:
            while True:
                try:
                    task = self._queue.get_nowait()
                except asyncio.QueueEmpty:
                    return None

                self._queued_ids.discard(task.task_id)
                if task.status == TaskStatus.PENDING:
                    return task

    def get_task(self, task_id: str) -> Task | None:
        """Retrieve a task by its unique ID."""
        if not isinstance(task_id, str) or not task_id.strip():
            return None

        return self._tasks.get(task_id)

    def get_all_tasks(self) -> list[Task]:
        """Return detached snapshots of all tasks stored in the queue."""
        return [task.snapshot() for task in self._tasks.values()]

    def size(self) -> int:
        """Return the number of tasks waiting for execution."""
        return self._queue.qsize()
