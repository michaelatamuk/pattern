-- Dojo answers: one row per learner answer in the Socratic step machine.
CREATE TABLE dojo_answer (
  id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL REFERENCES session(id) ON DELETE CASCADE,
  step TEXT NOT NULL,
  answer_json TEXT NOT NULL,
  passed INTEGER NOT NULL DEFAULT 0,
  score REAL NOT NULL DEFAULT 0,
  feedback TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX idx_dojo_answer_step ON dojo_answer(session_id, step);
