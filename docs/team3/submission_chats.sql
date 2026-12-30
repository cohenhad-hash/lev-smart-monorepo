-- טבלאות צ'אט על עבודה שהוגשה (צוות 3 – AI, User Story 32, Task 250)
-- שומרות שיחות והודעות המקושרות להגשה ולסטודנטית, עם בידוד מלא ברמת RLS.

CREATE TABLE IF NOT EXISTS submission_chats (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    submission_id TEXT NOT NULL, -- TODO: להחליף ל-UUID REFERENCES submissions(id) כשטבלת ההגשות תיווצר
    student_id UUID NOT NULL DEFAULT auth.uid(),
    context JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    UNIQUE (submission_id, student_id)
);

CREATE TABLE IF NOT EXISTS submission_chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chat_id UUID NOT NULL REFERENCES submission_chats(id) ON DELETE CASCADE,
    student_id UUID NOT NULL DEFAULT auth.uid(),
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL CHECK (char_length(content) > 0),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS submission_chats_student_submission_idx
    ON submission_chats (student_id, submission_id);

CREATE INDEX IF NOT EXISTS submission_chat_messages_chat_created_idx
    ON submission_chat_messages (chat_id, created_at ASC);

-- אבטחה (Task 252): כל סטודנטית יכולה לראות ולכתוב רק שיחות והודעות של ההגשות שלה.
ALTER TABLE submission_chats ENABLE ROW LEVEL SECURITY;
ALTER TABLE submission_chat_messages ENABLE ROW LEVEL SECURITY;

CREATE POLICY "students select own submission chats"
    ON submission_chats FOR SELECT TO authenticated
    USING (student_id = auth.uid());

CREATE POLICY "students insert own submission chats"
    ON submission_chats FOR INSERT TO authenticated
    WITH CHECK (student_id = auth.uid());

CREATE POLICY "students update own submission chats"
    ON submission_chats FOR UPDATE TO authenticated
    USING (student_id = auth.uid())
    WITH CHECK (student_id = auth.uid());

CREATE POLICY "students select own submission chat messages"
    ON submission_chat_messages FOR SELECT TO authenticated
    USING (student_id = auth.uid());

CREATE POLICY "students insert own submission chat messages"
    ON submission_chat_messages FOR INSERT TO authenticated
    WITH CHECK (
        student_id = auth.uid()
        AND EXISTS (
            SELECT 1 FROM submission_chats
            WHERE submission_chats.id = chat_id
              AND submission_chats.student_id = auth.uid()
        )
    );
