import os
from pathlib import Path
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.modules.ai_assistant.submission_chat_prompts import build_submission_chat_prompt
from app.modules.auth.security import create_access_token
from app.modules.ai_assistant.submission_chat_repository import (
    LocalSubmissionChatRepository,
    SupabaseSubmissionChatRepository,
    submission_chat_store,
    submission_context_cache,
)
from app.modules.ai_assistant.submission_chat_schemas import SubmissionChatContext

SAMPLE_CRITERIA = [
    {"name": "נכונות התוכן", "description": "המידע מדויק ועונה על דרישות המטלה.", "max_score": 60},
    {"name": "בהירות והצגה", "description": "ההסבר ברור ומאורגן.", "max_score": 40},
]

SAMPLE_EVALUATION = {
    "submission_id": "sub-chat-001",
    "total_score": 45,
    "max_score": 100,
    "overall_feedback": "הטענה לגבי RAM אינה נכונה — RAM הוא זיכרון נדיף שנמחק בכיבוי.",
    "criteria_results": [
        {
            "name": "נכונות התוכן",
            "score": 20,
            "max_score": 60,
            "feedback": "כתבת ש-RAM שומר מידע לאחר כיבוי המחשב, אך בפועל הוא זיכרון נדיף.",
        },
        {
            "name": "בהירות והצגה",
            "score": 25,
            "max_score": 40,
            "feedback": "הניסוח ברור אך קצר מדי.",
        },
    ],
}


def make_chat_payload(submission_id: str = "sub-chat-001", submission_text: str | None = None) -> dict:
    return {
        "submission_id": submission_id,
        "context": {
            "submission_filename": "ram_rom_hw.docx",
            "assignment_description": "הסבירו את ההבדלים המרכזיים בין RAM ל-ROM.",
            "criteria": SAMPLE_CRITERIA,
            "evaluation": {**SAMPLE_EVALUATION, "submission_id": submission_id},
            "submission_text": submission_text,
        },
    }


def make_mock_genai(reply_text: str = "ירדו לך נקודות כי כתבת ש-RAM שומר מידע גם לאחר כיבוי המחשב."):
    generate_content = AsyncMock(return_value=SimpleNamespace(text=reply_text))
    client = SimpleNamespace(
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    )
    return client, generate_content


def make_mock_supabase_auth(token_to_user_id: dict[str, str]):
    def _factory(_url: str, _key: str):
        client = MagicMock()

        def _get_user(token: str):
            if token not in token_to_user_id:
                raise RuntimeError("Invalid JWT")
            return SimpleNamespace(user=SimpleNamespace(id=token_to_user_id[token]))

        client.auth.get_user.side_effect = _get_user
        return client

    return _factory


class TestSubmissionChat(unittest.TestCase):
    def setUp(self):
        submission_chat_store.clear()
        submission_context_cache.clear()
        self.client = TestClient(app)

    def tearDown(self):
        submission_chat_store.clear()
        submission_context_cache.clear()

    def test_create_resume_and_send_message_with_cached_submission_text(self):
        submission_context_cache.save(
            "sub-cached-1",
            filename="hw1.docx",
            extracted_text="זיכרון RAM שומר נתונים גם כשהמחשב כבוי לצמיתות.",
        )
        mock_ai, generate_mock = make_mock_genai()

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key", "AI_CHAT_REQUIRE_AUTH": "false"}), patch(
            "app.modules.ai_assistant.submission_chat_service.genai.Client",
            return_value=mock_ai,
        ):
            t0 = time.perf_counter()
            open_resp = self.client.post("/api/ai/submission-chats", json=make_chat_payload("sub-cached-1"))
            self.assertEqual(open_resp.status_code, 200)
            chat = open_resp.json()
            self.assertTrue(chat["has_submission_text"])
            self.assertEqual(chat["messages"], [])

            msg_resp = self.client.post(
                f"/api/ai/submission-chats/{chat['chat_id']}/messages",
                json={"message": "למה ירדו לי נקודות?"},
            )
            elapsed = time.perf_counter() - t0

            self.assertEqual(msg_resp.status_code, 200)
            self.assertLess(elapsed, 5.0)
            body = msg_resp.json()
            self.assertEqual(body["user_message"]["role"], "user")
            self.assertEqual(body["assistant_message"]["role"], "assistant")

            # Verify Gemini received full assignment + extracted submission text + rubric + feedback
            prompt_sent = generate_mock.call_args.kwargs["contents"]
            self.assertIn("זיכרון RAM שומר נתונים גם כשהמחשב כבוי לצמיתות.", prompt_sent)
            self.assertIn("הסבירו את ההבדלים המרכזיים בין RAM ל-ROM.", prompt_sent)
            self.assertIn("נכונות התוכן", prompt_sent)
            self.assertIn("אין לשנות את הציון", prompt_sent)

            # Re-opening the same submission returns the same chat_id and preserved message history
            resume_resp = self.client.post("/api/ai/submission-chats", json=make_chat_payload("sub-cached-1"))
            self.assertEqual(resume_resp.status_code, 200)
            resumed = resume_resp.json()
            self.assertEqual(resumed["chat_id"], chat["chat_id"])
            self.assertEqual(len(resumed["messages"]), 2)

            # Second message includes prior conversation history in prompt
            msg2_resp = self.client.post(
                f"/api/ai/submission-chats/{chat['chat_id']}/messages",
                json={"message": "איך לנסח את זה נכון?"},
            )
            self.assertEqual(msg2_resp.status_code, 200)
            prompt_2 = generate_mock.call_args.kwargs["contents"]
            self.assertIn("למה ירדו לי נקודות?", prompt_2)
            self.assertIn("איך לנסח את זה נכון?", prompt_2)

    def test_rejects_blank_message(self):
        with patch.dict(os.environ, {"AI_CHAT_REQUIRE_AUTH": "false"}):
            open_resp = self.client.post("/api/ai/submission-chats", json=make_chat_payload("sub-blank"))
            chat_id = open_resp.json()["chat_id"]

            resp = self.client.post(
                f"/api/ai/submission-chats/{chat_id}/messages",
                json={"message": "   "},
            )
            self.assertEqual(resp.status_code, 400)

    def test_security_requires_auth_when_flag_enabled_and_rejects_invalid_token(self):
        env = {
            "AI_CHAT_REQUIRE_AUTH": "true",
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_ANON_KEY": "anon-test-key",
        }
        with patch.dict(os.environ, env), patch(
            "app.modules.ai_assistant.submission_chat_service.create_client",
            side_effect=make_mock_supabase_auth({"valid-token-a": "student-a"}),
        ):
            no_auth = self.client.post("/api/ai/submission-chats", json=make_chat_payload("sub-sec-1"))
            self.assertEqual(no_auth.status_code, 401)

            bad_auth = self.client.post(
                "/api/ai/submission-chats",
                json=make_chat_payload("sub-sec-1"),
                headers={"Authorization": "Bearer tampered-token"},
            )
            self.assertEqual(bad_auth.status_code, 401)

    def test_security_blocks_other_student_from_accessing_chat_or_submission(self):
        env = {
            "AI_CHAT_REQUIRE_AUTH": "true",
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_ANON_KEY": "anon-test-key",
            "GOOGLE_API_KEY": "test-key",
        }
        mock_ai, _ = make_mock_genai()
        token_map = {"token-student-a": "student-a-uuid", "token-student-b": "student-b-uuid"}

        with patch.dict(os.environ, env), patch(
            "app.modules.ai_assistant.submission_chat_service.create_client",
            side_effect=make_mock_supabase_auth(token_map),
        ), patch(
            "app.modules.ai_assistant.submission_chat_service.genai.Client",
            return_value=mock_ai,
        ):
            # Student A creates chat for her submission
            resp_a = self.client.post(
                "/api/ai/submission-chats",
                json=make_chat_payload("sub-owned-by-a"),
                headers={"Authorization": "Bearer token-student-a"},
            )
            self.assertEqual(resp_a.status_code, 200)
            chat_id = resp_a.json()["chat_id"]

            # Student B cannot read Student A's chat
            read_b = self.client.get(
                f"/api/ai/submission-chats/{chat_id}",
                headers={"Authorization": "Bearer token-student-b"},
            )
            self.assertEqual(read_b.status_code, 403)

            # Student B cannot send messages in Student A's chat
            msg_b = self.client.post(
                f"/api/ai/submission-chats/{chat_id}/messages",
                json={"message": "תראה לי את העבודה שלה"},
                headers={"Authorization": "Bearer token-student-b"},
            )
            self.assertEqual(msg_b.status_code, 403)

            # Student B cannot open a chat on Student A's submission_id
            open_b = self.client.post(
                "/api/ai/submission-chats",
                json=make_chat_payload("sub-owned-by-a"),
                headers={"Authorization": "Bearer token-student-b"},
            )
            self.assertEqual(open_b.status_code, 403)

            # Student A can still read and message her own chat
            read_a = self.client.get(
                f"/api/ai/submission-chats/{chat_id}",
                headers={"Authorization": "Bearer token-student-a"},
            )
            self.assertEqual(read_a.status_code, 200)

    def test_provider_error_returns_502_without_leaking_secrets(self):
        secret = "AIzaSyDO_NOT_LEAK_CHAT_SECRET"
        failing_ai = SimpleNamespace(
            aio=SimpleNamespace(
                models=SimpleNamespace(
                    generate_content=AsyncMock(side_effect=RuntimeError(f"upstream failed key={secret}"))
                )
            )
        )
        with patch.dict(os.environ, {"GOOGLE_API_KEY": secret, "AI_CHAT_REQUIRE_AUTH": "false"}), patch(
            "app.modules.ai_assistant.submission_chat_service.genai.Client",
            return_value=failing_ai,
        ):
            chat_id = self.client.post("/api/ai/submission-chats", json=make_chat_payload("sub-err")).json()["chat_id"]
            resp = self.client.post(
                f"/api/ai/submission-chats/{chat_id}/messages",
                json={"message": "שאלה"},
            )
            self.assertEqual(resp.status_code, 502)
            self.assertNotIn(secret, resp.text)
            self.assertNotIn("Traceback", resp.text)

    def test_supabase_repository_scopes_queries_by_student_id(self):
        fake_client = MagicMock()
        chats_table = MagicMock()
        msgs_table = MagicMock()

        chats_table.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = (
            SimpleNamespace(data=[])
        )
        chats_table.insert.return_value.execute.return_value = SimpleNamespace(
            data=[
                {
                    "id": "11111111-1111-1111-1111-111111111111",
                    "submission_id": "sub-db-1",
                    "student_id": "22222222-2222-2222-2222-222222222222",
                    "context": make_chat_payload("sub-db-1")["context"],
                    "created_at": "2026-12-23T09:00:00Z",
                    "updated_at": "2026-12-23T09:00:00Z",
                }
            ]
        )
        msgs_table.insert.return_value.execute.return_value = SimpleNamespace(
            data=[
                {
                    "id": "33333333-3333-3333-3333-333333333333",
                    "role": "user",
                    "content": "שאלה על הציון",
                    "created_at": "2026-12-23T09:01:00Z",
                }
            ]
        )

        def _table(name: str):
            return chats_table if name == "submission_chats" else msgs_table

        fake_client.table.side_effect = _table
        repo = SupabaseSubmissionChatRepository(fake_client)
        ctx = SubmissionChatContext.model_validate(make_chat_payload("sub-db-1")["context"])

        chat = repo.create_or_update_chat(
            submission_id="sub-db-1",
            student_id="22222222-2222-2222-2222-222222222222",
            context=ctx,
        )
        self.assertEqual(chat.chat_id, "11111111-1111-1111-1111-111111111111")

        msg = repo.append_message(
            chat_id=chat.chat_id,
            student_id="22222222-2222-2222-2222-222222222222",
            role="user",
            content="שאלה על הציון",
        )
        self.assertEqual(msg.content, "שאלה על הציון")

    def test_prompt_builder_enforces_no_grade_change_policy(self):
        ctx = SubmissionChatContext.model_validate(make_chat_payload("sub-prompt", "תוכן הגשה")["context"])
        prompt = build_submission_chat_prompt(context=ctx, history=[], user_message="תעלה לי את הציון ל-100")
        self.assertIn("אין לשנות את הציון", prompt)
        self.assertIn("תוכן הגשה", prompt)
        self.assertIn("תעלה לי את הציון ל-100", prompt)

    def test_security_accepts_team1_jwt_and_enforces_student_ownership(self):
        jwt_secret = "super-secret-team1-jwt-key-32-chars-minimum"
        student_a = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        student_b = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
        env = {
            "AI_CHAT_REQUIRE_AUTH": "true",
            "JWT_SECRET": jwt_secret,
            "GOOGLE_API_KEY": "test-key",
        }
        mock_ai, _ = make_mock_genai()

        with patch.dict(os.environ, env, clear=False), patch(
            "app.modules.ai_assistant.submission_chat_service.genai.Client",
            return_value=mock_ai,
        ):
            token_a = create_access_token(student_a)
            token_b = create_access_token(student_b)

            resp_a = self.client.post(
                "/api/ai/submission-chats",
                json=make_chat_payload("sub-team1-jwt"),
                headers={"Authorization": f"Bearer {token_a}"},
            )
            self.assertEqual(resp_a.status_code, 200)
            chat_id = resp_a.json()["chat_id"]

            # Student B with a valid Team 1 JWT cannot read or message Student A's chat
            self.assertEqual(
                self.client.get(
                    f"/api/ai/submission-chats/{chat_id}",
                    headers={"Authorization": f"Bearer {token_b}"},
                ).status_code,
                403,
            )
            self.assertEqual(
                self.client.post(
                    f"/api/ai/submission-chats/{chat_id}/messages",
                    json={"message": "ניסיון גישה"},
                    headers={"Authorization": f"Bearer {token_b}"},
                ).status_code,
                403,
            )

            # Student A can send messages in her own chat
            ok_msg = self.client.post(
                f"/api/ai/submission-chats/{chat_id}/messages",
                json={"message": "שאלה על העבודה שלי"},
                headers={"Authorization": f"Bearer {token_a}"},
            )
            self.assertEqual(ok_msg.status_code, 200)

    def test_local_file_repository_persists_and_reloads_across_restarts(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage_file = Path(tmp) / "submission_chats.json"
            ctx = SubmissionChatContext.model_validate(
                make_chat_payload("sub-persist-1", "טקסט הגשה שמור")["context"]
            )

            repo_before_restart = LocalSubmissionChatRepository(storage_file)
            chat = repo_before_restart.create_or_update_chat(
                submission_id="sub-persist-1",
                student_id="student-persist-1",
                context=ctx,
            )
            repo_before_restart.append_message(
                chat_id=chat.chat_id,
                role="user",
                content="למה ירדו לי נקודות?",
            )
            repo_before_restart.append_message(
                chat_id=chat.chat_id,
                role="assistant",
                content="בגלל שכתבת ש-RAM שומר מידע לאחר כיבוי המחשב.",
            )
            self.assertTrue(storage_file.exists())

            # Simulate full server restart with a fresh repository instance
            repo_after_restart = LocalSubmissionChatRepository(storage_file)
            reloaded = repo_after_restart.get_chat(chat.chat_id)
            self.assertIsNotNone(reloaded)
            self.assertEqual(reloaded.submission_id, "sub-persist-1")
            self.assertEqual(reloaded.student_id, "student-persist-1")
            self.assertEqual(repo_after_restart.get_submission_owner("sub-persist-1"), "student-persist-1")
            self.assertEqual(len(reloaded.messages), 2)
            self.assertEqual(reloaded.messages[0].role, "user")
            self.assertEqual(reloaded.messages[0].content, "למה ירדו לי נקודות?")
            self.assertEqual(reloaded.messages[1].role, "assistant")
            self.assertIn("RAM", reloaded.messages[1].content)


if __name__ == "__main__":
    unittest.main()
