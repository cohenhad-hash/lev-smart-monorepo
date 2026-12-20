"""Standalone 1,000-concurrent-request load benchmark for POST /api/ai/evaluate.

Usage (inside backend container):
    python tests/load_test_evaluation.py --requests 1000
"""

import argparse
import asyncio
import os
import statistics
import sys
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.test_ai_evaluation_nfr import (  # noqa: E402
    EVALUATION_SLA_SECONDS,
    UPLOAD_SLA_SECONDS,
    mock_genai_client,
    post_evaluate_asgi,
)


async def run_load_test(total_requests: int) -> int:
    sample_pdf = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
    canned = {
        "total_score": 90,
        "max_score": 100,
        "overall_feedback": "עבודה טובה ומסודרת.",
        "criteria_results": [
            {"name": "נכונות התוכן", "score": 54, "max_score": 60, "feedback": "מדויק."},
            {"name": "בהירות והצגה", "score": 36, "max_score": 40, "feedback": "ברור."},
        ],
    }
    client = mock_genai_client(responses=[canned])

    with patch.dict(os.environ, {"GOOGLE_API_KEY": "load-test-key"}, clear=False), patch(
        "app.modules.ai_assistant.evaluation_service.genai.Client",
        return_value=client,
    ):
        wall_start = time.perf_counter()
        results = await asyncio.gather(
            *[
                post_evaluate_asgi(
                    filename=f"revised_{i}.pdf",
                    file_bytes=sample_pdf,
                    content_type="application/pdf",
                    submission_id=f"bench-{i}",
                )
                for i in range(total_requests)
            ]
        )
        wall_elapsed = time.perf_counter() - wall_start

    ok_count = sum(1 for status, _, _ in results if status == 200)
    fail_count = total_requests - ok_count
    latencies = sorted(elapsed for _, _, elapsed in results)
    p50 = statistics.median(latencies)
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
    p99 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.99))]
    throughput = total_requests / wall_elapsed if wall_elapsed > 0 else 0.0

    print("=== LEV Smart Evaluation Load Test Summary ===")
    print(f"Total requests : {total_requests}")
    print(f"Succeeded (200): {ok_count}")
    print(f"Failed         : {fail_count}")
    print(f"Total wall time: {wall_elapsed:.3f}s")
    print(f"Throughput     : {throughput:.1f} req/s")
    print(f"Latency min    : {latencies[0]*1000:.1f} ms")
    print(f"Latency p50    : {p50*1000:.1f} ms")
    print(f"Latency p95    : {p95*1000:.1f} ms  (Upload SLA < {UPLOAD_SLA_SECONDS*1000:.0f} ms)")
    print(f"Latency p99    : {p99*1000:.1f} ms")
    print(f"Latency max    : {latencies[-1]*1000:.1f} ms  (Eval SLA < {EVALUATION_SLA_SECONDS*1000:.0f} ms)")

    sla_passed = fail_count == 0 and p95 < UPLOAD_SLA_SECONDS and latencies[-1] < EVALUATION_SLA_SECONDS
    print(f"SLA verdict    : {'PASS' if sla_passed else 'FAIL'}")
    return 0 if sla_passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Run concurrent load test for POST /api/ai/evaluate")
    parser.add_argument("--requests", type=int, default=1000, help="Number of concurrent requests")
    args = parser.parse_args()
    return asyncio.run(run_load_test(args.requests))


if __name__ == "__main__":
    raise SystemExit(main())
