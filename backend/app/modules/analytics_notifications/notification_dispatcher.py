import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Callable, Optional

from .notification_job_schemas import NotificationJob

logger = logging.getLogger(__name__)


class INotificationDispatcher(ABC):
    """Abstract dispatcher contract decoupled from external providers (email/SMS/push)."""

    @abstractmethod
    async def dispatch(self, job: NotificationJob) -> None:
        """Send a notification job or raise an exception on transient/permanent failure."""
        raise NotImplementedError


class MockNotificationDispatcher(INotificationDispatcher):
    """Mock/No-op dispatcher for dev and automated testing with injectable behavior."""

    def __init__(
        self,
        simulated_delay_seconds: float = 0.0,
        fail_times_before_success: int = 0,
        always_fail: bool = False,
        on_dispatch: Optional[Callable[[NotificationJob], None]] = None,
    ) -> None:
        self.simulated_delay_seconds = simulated_delay_seconds
        self.fail_times_before_success = fail_times_before_success
        self.always_fail = always_fail
        self.on_dispatch = on_dispatch
        self.dispatched_jobs: list[NotificationJob] = []
        self._attempt_counts: dict[str, int] = {}

    async def dispatch(self, job: NotificationJob) -> None:
        if self.simulated_delay_seconds > 0:
            await asyncio.sleep(self.simulated_delay_seconds)

        count = self._attempt_counts.get(job.job_id, 0) + 1
        self._attempt_counts[job.job_id] = count

        if self.always_fail:
            raise RuntimeError("MockDispatcher: simulated permanent failure")

        if count <= self.fail_times_before_success:
            raise RuntimeError(
                f"MockDispatcher: simulated transient failure (attempt {count})"
            )

        self.dispatched_jobs.append(job)
        if self.on_dispatch:
            self.on_dispatch(job)
        logger.info("Dispatched notification job_id=%s type=%s", job.job_id, job.notification_type)
