-- נקודות משוב מחולקות לפי סוג (צוות 3 – AI): מה בוצע טוב / מה לתקן / הצעה לשיפור
-- כל נקודה מקושרת להגשה ולקריטריון במחוון. כל יצירת משוב נשמרת יחד (אותו created_at).
CREATE TABLE feedback_points (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    submission_id TEXT NOT NULL, -- TODO: להחליף ל-UUID REFERENCES submissions(id) כשצוות 2 תיצור את טבלת ההגשות
    student_id UUID NOT NULL DEFAULT auth.uid(),
    criterion TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('good', 'fix', 'improve')),
    text TEXT NOT NULL CHECK (length(trim(text)) > 0),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- טעינה מהירה של המשוב של הגשה
CREATE INDEX feedback_points_submission_idx
    ON feedback_points (submission_id, created_at DESC);

-- אבטחה: כל סטודנטית שומרת וקוראת רק את המשוב של ההגשות שלה.
ALTER TABLE feedback_points ENABLE ROW LEVEL SECURITY;

CREATE POLICY "students insert own feedback points"
    ON feedback_points FOR INSERT TO authenticated
    WITH CHECK (student_id = auth.uid());

CREATE POLICY "students read own feedback points"
    ON feedback_points FOR SELECT TO authenticated
    USING (student_id = auth.uid());