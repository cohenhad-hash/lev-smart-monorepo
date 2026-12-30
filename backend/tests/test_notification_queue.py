import asyncio
import time

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.analytics_notifications.notification_dispatcher import (
    MockNotificationDispatcher,
)
from app.modules.analytics_notifications.notification_job_schemas import JobStatus
from app.modules.analytics_notifications.notification_queue_service import (
    NotificationQueueService,
)
from app.modules.analytics_notifications.router import router as analytics_router

app = FastAPI()
app.include_router(analytics_router)
client = TestClient(app)


def test_enqueue_and_process_success():
    async def run():
        dispatcher = MockNotificationDispatcher()
        service = NotificationQueueService(dispatcher=dispatcher, base_backoff_seconds=0.01)
        service.start_worker()
        try:
            job, dedup = service.enqueue(
                notification_type="new_grade",
                payload={"student_id": "s1", "grade": 95},
                idempotency_key="grade-s1-a1",
            )
            assert not dedup
            assert job.status == JobStatus.QUEUED

            await service.drain()
            stored = service.get_job(job.job_id)
            assert stored is not None
            assert stored.status == JobStatus.COMPLETED
            assert stored.attempts == 1
            assert len(dispatcher.dispatched_jobs) == 1
        finally:
            await service.stop_worker()

    asyncio.run(run())


def test_idempotency_prevents_duplicates():
    async def run():
        dispatcher = MockNotificationDispatcher()
        service = NotificationQueueService(dispatcher=dispatcher, base_backoff_seconds=0.01)
        service.start_worker()
        try:
            j1, dedup1 = service.enqueue("deadline_reminder", {"a": 1}, idempotency_key="dup-key")
            j2, dedup2 = service.enqueue("deadline_reminder", {"a": 1}, idempotency_key="dup-key")
            assert not dedup1
            assert dedup2
            assert j1.job_id == j2.job_id

            await service.drain()
            assert len(dispatcher.dispatched_jobs) == 1
            assert service.get_metrics().deduplicated_count == 1
        finally:
            await service.stop_worker()

    asyncio.run(run())


def test_transient_failure_retries_and_succeeds_without_dlq():
    async def run():
        dispatcher = MockNotificationDispatcher(fail_times_before_success=2)
        service = NotificationQueueService(dispatcher=dispatcher, base_backoff_seconds=0.01)
        service.start_worker()
        try:
            job, _ = service.enqueue("pending_grading", {"course_id": "c1"}, max_attempts=3)
            await service.drain()

            stored = service.get_job(job.job_id)
            assert stored is not None
            assert stored.status == JobStatus.COMPLETED
            assert stored.attempts == 3
            metrics = service.get_metrics()
            assert metrics.retried_count == 2
            assert metrics.failed_dlq_count == 0
        finally:
            await service.stop_worker()

    asyncio.run(run())


def test_permanent_failure_moves_to_dlq():
    async def run():
        dispatcher = MockNotificationDispatcher(always_fail=True)
        service = NotificationQueueService(dispatcher=dispatcher, base_backoff_seconds=0.01)
        service.start_worker()
        try:
            job, _ = service.enqueue("new_grade", {"student_id": "s2"}, max_attempts=3)
            await service.drain()

            stored = service.get_job(job.job_id)
            assert stored is not None
            assert stored.status == JobStatus.FAILED
            assert stored.attempts == 3

            metrics = service.get_metrics()
            assert metrics.failed_dlq_count == 1
            assert metrics.dlq_items[0].job.job_id == job.job_id
            assert "permanent failure" in metrics.dlq_items[0].failure_reason
        finally:
            await service.stop_worker()

    asyncio.run(run())


def test_api_non_blocking_under_200ms_and_metrics_endpoint():
    start = time.perf_counter()
    for i in range(20):
        res = client.post(
            "/api/notifications/jobs",
            json={
                "notification_type": "new_grade",
                "payload": {"student_id": f"s{i}", "grade": 90},
                "idempotency_key": f"perf-test-{i}",
            },
        )
        assert res.status_code == 202
    elapsed_ms = (time.perf_counter() - start) * 1000
    avg_ms = elapsed_ms / 20
    assert avg_ms < 200, f"Expected avg enqueue < 200ms, got {avg_ms:.2f}ms"

    metrics_res = client.get("/api/notifications/jobs/metrics")
    assert metrics_res.status_code == 200
    body = metrics_res.json()
    assert "queued_count" in body
    assert "failed_dlq_count" in body

def test_enqueue_rejects_invalid_max_attempts():
    for bad_value in (0, -1):
        res = client.post(
            "/api/notifications/jobs",
            json={
                "notification_type": "new_grade",
                "payload": {"student_id": "s1"},
                "max_attempts": bad_value,
            },
        )
        assert res.status_code == 422
