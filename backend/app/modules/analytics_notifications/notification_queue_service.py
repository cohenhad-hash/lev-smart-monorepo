import asyncio
import logging
from typing import Dict, List, Optional, Tuple

from .notification_dispatcher import INotificationDispatcher, MockNotificationDispatcher
from .notification_job_schemas import (
    DeadLetterEntry,
    JobStatus,
    NotificationJob,
    QueueMetricsResponse,
)

logger = logging.getLogger(__name__)


class NotificationQueueService:
    """Async in-memory job queue with idempotency, background worker, retry backoff, and DLQ."""

    def __init__(
        self,
        dispatcher: Optional[INotificationDispatcher] = None,
        base_backoff_seconds: float = 0.05,
        max_backoff_seconds: float = 2.0,
    ) -> None:
        self.dispatcher: INotificationDispatcher = dispatcher or MockNotificationDispatcher()
        self.base_backoff_seconds = base_backoff_seconds
        self.max_backoff_seconds = max_backoff_seconds

        self._queue: asyncio.Queue[str] = asyncio.Queue()  # stores JSON-serialized NotificationJob
        self._jobs: Dict[str, NotificationJob] = {}
        self._idempotency_map: Dict[str, str] = {}
        self._dlq: List[DeadLetterEntry] = []

        self._worker_task: Optional[asyncio.Task[None]] = None
        self._running = False

        # Metrics
        self.completed_count = 0
        self.retried_count = 0
        self.deduplicated_count = 0

    def enqueue(
        self,
        notification_type: str,
        payload: dict,
        idempotency_key: Optional[str] = None,
        max_attempts: int = 3,
    ) -> Tuple[NotificationJob, bool]:
        """Serialize and enqueue a notification job without blocking the main thread."""
        if idempotency_key and idempotency_key in self._idempotency_map:
            existing_id = self._idempotency_map[idempotency_key]
            existing_job = self._jobs[existing_id]
            self.deduplicated_count += 1
            logger.info(
                "Deduplicated notification job idempotency_key=%s existing_job_id=%s",
                idempotency_key,
                existing_id,
            )
            return existing_job, True

        job = NotificationJob(
            notification_type=notification_type,
            payload=payload,
            idempotency_key=idempotency_key,
            max_attempts=max_attempts,
            status=JobStatus.QUEUED,
        )

        self._jobs[job.job_id] = job
        if idempotency_key:
            self._idempotency_map[idempotency_key] = job.job_id

        # Non-blocking put_nowait with JSON serialization
        self._queue.put_nowait(job.model_dump_json())
        logger.info(
            "Enqueued notification job_id=%s type=%s idempotency_key=%s",
            job.job_id,
            job.notification_type,
            idempotency_key,
        )
        return job, False

    def start_worker(self) -> None:
        if self._worker_task is None or self._worker_task.done():
            self._running = True
            self._worker_task = asyncio.create_task(self._worker_loop())
            logger.info("Notification background worker started")

    async def stop_worker(self) -> None:
        self._running = False
        if self._worker_task and not self._worker_task.done():
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        self._worker_task = None
        logger.info("Notification background worker stopped")

    async def process_single_job(self, serialized_job: str) -> NotificationJob:
        """Deserialize and execute a job with retry/backoff and DLQ fallback."""
        incoming = NotificationJob.model_validate_json(serialized_job)
        job = self._jobs.get(incoming.job_id, incoming)
        self._jobs[job.job_id] = job

        while job.attempts < job.max_attempts:
            job.attempts += 1
            job.mark_status(JobStatus.PROCESSING)

            try:
                await self.dispatcher.dispatch(job)
                job.mark_status(JobStatus.COMPLETED)
                self.completed_count += 1
                logger.info(
                    "Job completed job_id=%s attempts=%d",
                    job.job_id,
                    job.attempts,
                )
                return job
            except Exception as exc:
                error_msg = str(exc)
                if job.attempts < job.max_attempts:
                    job.mark_status(JobStatus.RETRYING, error=error_msg)
                    self.retried_count += 1
                    delay = min(
                        self.base_backoff_seconds * (2 ** (job.attempts - 1)),
                        self.max_backoff_seconds,
                    )
                    logger.warning(
                        "Job failed, retrying job_id=%s attempt=%d/%d backoff=%.3fs error=%s",
                        job.job_id,
                        job.attempts,
                        job.max_attempts,
                        delay,
                        error_msg,
                    )
                    await asyncio.sleep(delay)
                else:
                    job.mark_status(JobStatus.FAILED, error=error_msg)
                    entry = DeadLetterEntry(job=job, failure_reason=error_msg)
                    self._dlq.append(entry)
                    logger.error(
                        "Job moved to DLQ job_id=%s attempts=%d reason=%s",
                        job.job_id,
                        job.attempts,
                        error_msg,
                    )
                    return job

        return job

    async def _worker_loop(self) -> None:
        while self._running:
            serialized = await self._queue.get()
            try:
                await self.process_single_job(serialized)
            finally:
                self._queue.task_done()

    async def drain(self) -> None:
        """Wait until all currently queued jobs have finished processing."""
        await self._queue.join()

    def get_job(self, job_id: str) -> Optional[NotificationJob]:
        return self._jobs.get(job_id)

    def get_metrics(self) -> QueueMetricsResponse:
        processing_count = sum(
            1 for j in self._jobs.values() if j.status in (JobStatus.PROCESSING, JobStatus.RETRYING)
        )
        return QueueMetricsResponse(
            queued_count=self._queue.qsize(),
            processing_count=processing_count,
            completed_count=self.completed_count,
            retried_count=self.retried_count,
            failed_dlq_count=len(self._dlq),
            deduplicated_count=self.deduplicated_count,
            dlq_items=list(self._dlq),
        )


# Default singleton instance for FastAPI router
notification_queue_service = NotificationQueueService()
