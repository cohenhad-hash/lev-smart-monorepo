from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import threading
from uuid import uuid4

from supabase import Client

from .submission_chat_schemas import SubmissionChatContext

DEFAULT_LOCAL_STORAGE_PATH = (
    Path(__file__).resolve().parents[3] / ".data" / "submission_chats.json"
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class StoredMessage:
    id: str
    role: str
    content: str
    created_at: str


@dataclass
class StoredSubmissionChat:
    chat_id: str
    submission_id: str
    student_id: str
    context: SubmissionChatContext
    created_at: str
    updated_at: str
    messages: list[StoredMessage] = field(default_factory=list)


class SubmissionContextCache:
    """Bounded in-memory cache mapping submission_id -> extracted text from /api/ai/evaluate."""

    def __init__(self, max_entries: int = 200) -> None:
        self._max_entries = max_entries
        self._entries: OrderedDict[str, dict[str, str | None]] = OrderedDict()

    def save(
        self,
        submission_id: str | None,
        *,
        filename: str | None,
        extracted_text: str | None,
    ) -> None:
        if not submission_id:
            return
        self._entries[submission_id] = {
            "filename": filename,
            "extracted_text": extracted_text,
        }
        self._entries.move_to_end(submission_id)
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)

    def get(self, submission_id: str) -> dict[str, str | None] | None:
        return self._entries.get(submission_id)

    def clear(self) -> None:
        self._entries.clear()


class LocalSubmissionChatRepository:
    """Local JSON-backed repository mirroring docs/team3/submission_chats.sql.

    Used automatically when Supabase is not configured locally, preserving
    submission_chats and submission_chat_messages across browser refreshes and
    backend restarts.
    """

    def __init__(self, storage_path: Path | str | None = DEFAULT_LOCAL_STORAGE_PATH) -> None:
        self._storage_path = Path(storage_path) if storage_path is not None else None
        self._lock = threading.Lock()
        self._chats_by_id: dict[str, StoredSubmissionChat] = {}
        self._chat_id_by_key: dict[tuple[str, str], str] = {}
        self._submission_owner: dict[str, str] = {}
        self._load_from_disk()

    def _load_from_disk(self) -> None:
        if self._storage_path is None or not self._storage_path.exists():
            return
        try:
            raw = json.loads(self._storage_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return

        messages_by_chat: dict[str, list[StoredMessage]] = {}
        for row in raw.get("submission_chat_messages", []):
            chat_id = str(row["chat_id"])
            messages_by_chat.setdefault(chat_id, []).append(
                StoredMessage(
                    id=str(row["id"]),
                    role=str(row["role"]),
                    content=str(row["content"]),
                    created_at=str(row["created_at"]),
                )
            )

        for row in raw.get("submission_chats", []):
            try:
                context = SubmissionChatContext.model_validate(row["context"])
            except Exception:
                continue
            chat_id = str(row["id"])
            submission_id = str(row["submission_id"])
            student_id = str(row["student_id"])
            chat = StoredSubmissionChat(
                chat_id=chat_id,
                submission_id=submission_id,
                student_id=student_id,
                context=context,
                created_at=str(row["created_at"]),
                updated_at=str(row["updated_at"]),
                messages=messages_by_chat.get(chat_id, []),
            )
            self._chats_by_id[chat_id] = chat
            self._chat_id_by_key[(submission_id, student_id)] = chat_id
            self._submission_owner.setdefault(submission_id, student_id)

    def _save_to_disk(self) -> None:
        if self._storage_path is None:
            return
        payload = {
            "submission_chats": [
                {
                    "id": chat.chat_id,
                    "submission_id": chat.submission_id,
                    "student_id": chat.student_id,
                    "context": chat.context.model_dump(),
                    "created_at": chat.created_at,
                    "updated_at": chat.updated_at,
                }
                for chat in self._chats_by_id.values()
            ],
            "submission_chat_messages": [
                {
                    "id": msg.id,
                    "chat_id": chat.chat_id,
                    "student_id": chat.student_id,
                    "role": msg.role,
                    "content": msg.content,
                    "created_at": msg.created_at,
                }
                for chat in self._chats_by_id.values()
                for msg in chat.messages
            ],
        }
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._storage_path.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_path, self._storage_path)

    def get_submission_owner(self, submission_id: str) -> str | None:
        with self._lock:
            return self._submission_owner.get(submission_id)

    def create_or_update_chat(
        self,
        *,
        submission_id: str,
        student_id: str,
        context: SubmissionChatContext,
    ) -> StoredSubmissionChat:
        with self._lock:
            key = (submission_id, student_id)
            existing_id = self._chat_id_by_key.get(key)
            now = _utc_now_iso()
            if existing_id and existing_id in self._chats_by_id:
                chat = self._chats_by_id[existing_id]
                chat.context = context
                chat.updated_at = now
                self._save_to_disk()
                return chat

            chat_id = str(uuid4())
            chat = StoredSubmissionChat(
                chat_id=chat_id,
                submission_id=submission_id,
                student_id=student_id,
                context=context,
                created_at=now,
                updated_at=now,
                messages=[],
            )
            self._chats_by_id[chat_id] = chat
            self._chat_id_by_key[key] = chat_id
            self._submission_owner.setdefault(submission_id, student_id)
            self._save_to_disk()
            return chat

    def get_chat(self, chat_id: str) -> StoredSubmissionChat | None:
        with self._lock:
            return self._chats_by_id.get(chat_id)

    def append_message(self, *, chat_id: str, role: str, content: str) -> StoredMessage:
        with self._lock:
            chat = self._chats_by_id[chat_id]
            now = _utc_now_iso()
            msg = StoredMessage(
                id=str(uuid4()),
                role=role,
                content=content,
                created_at=now,
            )
            chat.messages.append(msg)
            chat.updated_at = now
            self._save_to_disk()
            return msg

    def clear(self) -> None:
        with self._lock:
            self._chats_by_id.clear()
            self._chat_id_by_key.clear()
            self._submission_owner.clear()
            if self._storage_path is not None and self._storage_path.exists():
                try:
                    self._storage_path.unlink()
                except OSError:
                    pass


InMemorySubmissionChatRepository = LocalSubmissionChatRepository


class SupabaseSubmissionChatRepository:
    """Supabase persistence repository matching docs/team3/submission_chats.sql (Task 250)."""

    def __init__(self, client: Client) -> None:
        self._client = client

    def create_or_update_chat(
        self,
        *,
        submission_id: str,
        student_id: str,
        context: SubmissionChatContext,
    ) -> StoredSubmissionChat:
        existing = (
            self._client.table("submission_chats")
            .select("id, submission_id, student_id, context, created_at, updated_at")
            .eq("submission_id", submission_id)
            .eq("student_id", student_id)
            .limit(1)
            .execute()
        )
        context_payload = context.model_dump()
        now = _utc_now_iso()

        if existing.data:
            row = existing.data[0]
            self._client.table("submission_chats").update(
                {"context": context_payload, "updated_at": now}
            ).eq("id", row["id"]).eq("student_id", student_id).execute()
            messages = self._load_messages(row["id"])
            return StoredSubmissionChat(
                chat_id=str(row["id"]),
                submission_id=str(row["submission_id"]),
                student_id=str(row["student_id"]),
                context=context,
                created_at=str(row["created_at"]),
                updated_at=now,
                messages=messages,
            )

        inserted = (
            self._client.table("submission_chats")
            .insert(
                {
                    "submission_id": submission_id,
                    "student_id": student_id,
                    "context": context_payload,
                }
            )
            .execute()
        )
        row = inserted.data[0]
        return StoredSubmissionChat(
            chat_id=str(row["id"]),
            submission_id=str(row["submission_id"]),
            student_id=str(row["student_id"]),
            context=context,
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            messages=[],
        )

    def get_chat(self, chat_id: str) -> StoredSubmissionChat | None:
        res = (
            self._client.table("submission_chats")
            .select("id, submission_id, student_id, context, created_at, updated_at")
            .eq("id", chat_id)
            .limit(1)
            .execute()
        )
        if not res.data:
            return None
        row = res.data[0]
        return StoredSubmissionChat(
            chat_id=str(row["id"]),
            submission_id=str(row["submission_id"]),
            student_id=str(row["student_id"]),
            context=SubmissionChatContext.model_validate(row["context"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            messages=self._load_messages(str(row["id"])),
        )

    def append_message(
        self,
        *,
        chat_id: str,
        student_id: str,
        role: str,
        content: str,
    ) -> StoredMessage:
        inserted = (
            self._client.table("submission_chat_messages")
            .insert(
                {
                    "chat_id": chat_id,
                    "student_id": student_id,
                    "role": role,
                    "content": content,
                }
            )
            .execute()
        )
        row = inserted.data[0]
        return StoredMessage(
            id=str(row["id"]),
            role=str(row["role"]),
            content=str(row["content"]),
            created_at=str(row["created_at"]),
        )

    def _load_messages(self, chat_id: str) -> list[StoredMessage]:
        res = (
            self._client.table("submission_chat_messages")
            .select("id, role, content, created_at")
            .eq("chat_id", chat_id)
            .order("created_at", desc=False)
            .execute()
        )
        return [
            StoredMessage(
                id=str(row["id"]),
                role=str(row["role"]),
                content=str(row["content"]),
                created_at=str(row["created_at"]),
            )
            for row in (res.data or [])
        ]


submission_context_cache = SubmissionContextCache()
_configured_storage = os.getenv("AI_CHAT_STORAGE_PATH")
submission_chat_store = LocalSubmissionChatRepository(
    Path(_configured_storage) if _configured_storage else DEFAULT_LOCAL_STORAGE_PATH
)
