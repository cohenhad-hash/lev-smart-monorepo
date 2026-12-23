-- טבלת הערכות מקדימות (צוות 3 – AI) – נפרדת מההגשה הסופית
-- כל בקשה להערכה מקדימה נשמרת כשורה חדשה (היסטוריה), ולא משנה את ההגשה או את הציון הסופי.
CREATE TABLE pre_evaluations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id UUID NOT NULL DEFAULT auth.uid(),
    assignment_id TEXT NOT NULL, -- TODO: להחליף ל-UUID REFERENCES assignments(id) כשצוות 2 תיצור את טבלת המטלות
    total_score NUMERIC NOT NULL CHECK (total_score >= 0),
    max_score NUMERIC NOT NULL CHECK (max_score > 0),
    result JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- חיפוש מהיר של ההיסטוריה של סטודנטית במטלה
CREATE INDEX pre_evaluations_student_assignment_idx
    ON pre_evaluations (student_id, assignment_id, created_at DESC);

-- אבטחה: כל סטודנטית רואה ושומרת רק את ההערכות המקדימות שלה.
-- אין הרשאת UPDATE או DELETE, כך שההיסטוריה לא נדרסת.
ALTER TABLE pre_evaluations ENABLE ROW LEVEL SECURITY;

CREATE POLICY "students insert own pre-evaluations"
    ON pre_evaluations FOR INSERT TO authenticated
    WITH CHECK (student_id = auth.uid());

CREATE POLICY "students read own pre-evaluations"
    ON pre_evaluations FOR SELECT TO authenticated
    USING (student_id = auth.uid());