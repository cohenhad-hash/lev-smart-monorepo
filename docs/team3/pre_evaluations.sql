-- טבלת הערכות מקדימות (צוות 3 – AI) – נפרדת מההגשה הסופית
-- כל בקשה להערכה מקדימה נשמרת כשורה חדשה (היסטוריה), ולא משנה את ההגשה או את הציון הסופי.
CREATE TABLE pre_evaluations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id UUID NOT NULL,
    assignment_id TEXT NOT NULL, -- TODO: להחליף ל-UUID REFERENCES assignments(id) כשצוות 2 תיצור את טבלת המטלות
    total_score NUMERIC NOT NULL CHECK (total_score >= 0),
    max_score NUMERIC NOT NULL CHECK (max_score > 0),
    result JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- חיפוש מהיר של ההיסטוריה של סטודנטית במטלה
CREATE INDEX pre_evaluations_student_assignment_idx
    ON pre_evaluations (student_id, assignment_id, created_at DESC);

-- אבטחה: הגישה לטבלה רק דרך השרת (SUPABASE_SERVICE_ROLE_KEY), שמזהה את הסטודנטית לפי הטוקן של ההתחברות.
-- RLS מופעל בלי policies, כך שאי אפשר לקרוא, לשנות או למחוק ישירות עם המפתח הציבורי (anon).
-- השרת רק מוסיף שורות, כך שההיסטוריה לא נדרסת.
ALTER TABLE pre_evaluations ENABLE ROW LEVEL SECURITY;