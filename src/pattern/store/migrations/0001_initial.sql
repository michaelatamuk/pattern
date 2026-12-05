-- Pattern v0 schema. Text ids, UTC ISO timestamps, JSON stored as text.

CREATE TABLE profile (
  id TEXT PRIMARY KEY,
  target_role TEXT NOT NULL DEFAULT '',
  seniority TEXT NOT NULL DEFAULT '',
  companies_json TEXT NOT NULL DEFAULT '[]',
  timeline_weeks INTEGER NOT NULL DEFAULT 6,
  weekly_hours INTEGER NOT NULL DEFAULT 8,
  language TEXT NOT NULL DEFAULT 'python',
  interview_date TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE pattern (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  family TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  difficulty TEXT NOT NULL DEFAULT 'medium'
);

CREATE TABLE pattern_edge (
  source TEXT NOT NULL REFERENCES pattern(id),
  target TEXT NOT NULL REFERENCES pattern(id),
  strength TEXT NOT NULL DEFAULT 'hard',
  rationale TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (source, target)
);

CREATE TABLE problem (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  statement TEXT NOT NULL,
  source_kind TEXT NOT NULL DEFAULT 'curated',
  source_url TEXT NOT NULL DEFAULT '',
  difficulty TEXT NOT NULL DEFAULT 'easy',
  primary_pattern TEXT NOT NULL REFERENCES pattern(id),
  patterns_json TEXT NOT NULL DEFAULT '[]',
  examples_json TEXT NOT NULL DEFAULT '[]',
  constraints_json TEXT NOT NULL DEFAULT '[]',
  starter_code_json TEXT NOT NULL DEFAULT '{}',
  tests_json TEXT NOT NULL DEFAULT '{}',
  hints_json TEXT NOT NULL DEFAULT '[]',
  reference_solution TEXT NOT NULL DEFAULT '',
  attribution TEXT NOT NULL DEFAULT '',
  license TEXT NOT NULL DEFAULT 'original',
  created_at TEXT NOT NULL
);
CREATE INDEX idx_problem_pattern ON problem(primary_pattern);

CREATE TABLE variant (
  id TEXT PRIMARY KEY,
  parent_problem_id TEXT REFERENCES problem(id),
  pattern_id TEXT NOT NULL REFERENCES pattern(id),
  statement TEXT NOT NULL,
  tests_json TEXT NOT NULL,
  reference_solution TEXT NOT NULL,
  surface TEXT NOT NULL DEFAULT '',
  difficulty TEXT NOT NULL DEFAULT 'medium',
  source TEXT NOT NULL DEFAULT 'curated',
  generated_by_run TEXT,
  verified_at TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_variant_pattern ON variant(pattern_id);

CREATE TABLE plan (
  id TEXT PRIMARY KEY,
  profile_id TEXT NOT NULL REFERENCES profile(id),
  version INTEGER NOT NULL DEFAULT 1,
  weeks INTEGER NOT NULL,
  focus_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'active',
  created_by TEXT NOT NULL DEFAULT 'user',
  created_at TEXT NOT NULL
);

CREATE TABLE plan_item (
  id TEXT PRIMARY KEY,
  plan_id TEXT NOT NULL REFERENCES plan(id) ON DELETE CASCADE,
  week INTEGER NOT NULL,
  pattern_id TEXT NOT NULL REFERENCES pattern(id),
  target_minutes INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'planned'
);

CREATE TABLE mission (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL,
  title TEXT NOT NULL,
  goal TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'proposed',
  due_at TEXT,
  plan_json TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE mission_step (
  id TEXT PRIMARY KEY,
  mission_id TEXT NOT NULL REFERENCES mission(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  title TEXT NOT NULL,
  owner TEXT NOT NULL DEFAULT 'agent',
  status TEXT NOT NULL DEFAULT 'pending',
  due_at TEXT,
  output_json TEXT NOT NULL DEFAULT '{}',
  agent_run_id TEXT
);

CREATE TABLE mission_event (
  id TEXT PRIMARY KEY,
  mission_id TEXT NOT NULL REFERENCES mission(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  summary TEXT NOT NULL,
  data_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE TABLE session (
  id TEXT PRIMARY KEY,
  problem_id TEXT REFERENCES problem(id),
  variant_id TEXT REFERENCES variant(id),
  pattern_id TEXT NOT NULL REFERENCES pattern(id),
  language TEXT NOT NULL DEFAULT 'python',
  code TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'active',
  started_at TEXT NOT NULL,
  ended_at TEXT,
  hints_used INTEGER NOT NULL DEFAULT 0,
  tests_passed INTEGER NOT NULL DEFAULT 0,
  tests_total INTEGER NOT NULL DEFAULT 0,
  complexity TEXT NOT NULL DEFAULT '',
  explanation TEXT NOT NULL DEFAULT '',
  explanation_rubric_json TEXT NOT NULL DEFAULT '{}',
  time_spent_seconds INTEGER NOT NULL DEFAULT 0,
  solution_revealed INTEGER NOT NULL DEFAULT 0,
  pasted INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX idx_session_pattern ON session(pattern_id);

CREATE TABLE hint (
  id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL REFERENCES session(id) ON DELETE CASCADE,
  level INTEGER NOT NULL,
  text TEXT NOT NULL,
  requested_at TEXT NOT NULL,
  policy_reason TEXT NOT NULL DEFAULT ''
);

CREATE TABLE evidence (
  id TEXT PRIMARY KEY,
  pattern_id TEXT NOT NULL REFERENCES pattern(id),
  problem_id TEXT,
  variant_id TEXT,
  session_id TEXT,
  kind TEXT NOT NULL,
  quality REAL NOT NULL DEFAULT 1.0,
  payload_json TEXT NOT NULL,
  payload_hash TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_evidence_pattern ON evidence(pattern_id, created_at);
CREATE UNIQUE INDEX idx_evidence_hash ON evidence(payload_hash);

CREATE TABLE mastery_note (
  pattern_id TEXT PRIMARY KEY REFERENCES pattern(id),
  user_confidence INTEGER,
  user_override_level TEXT,
  note TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);

CREATE TABLE review (
  id TEXT PRIMARY KEY,
  pattern_id TEXT NOT NULL REFERENCES pattern(id),
  evidence_id TEXT,
  variant_id TEXT,
  interval_days INTEGER NOT NULL DEFAULT 1,
  due_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'due',
  recall_prompt TEXT NOT NULL DEFAULT '',
  completed_at TEXT,
  result_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX idx_review_due ON review(status, due_at);

CREATE TABLE mock (
  id TEXT PRIMARY KEY,
  company TEXT NOT NULL DEFAULT '',
  role TEXT NOT NULL DEFAULT '',
  pattern_id TEXT NOT NULL DEFAULT 'two-pointers',
  started_at TEXT NOT NULL,
  ended_at TEXT,
  status TEXT NOT NULL DEFAULT 'active',
  transcript_json TEXT NOT NULL DEFAULT '[]',
  rubric_json TEXT NOT NULL DEFAULT '{}',
  feedback TEXT NOT NULL DEFAULT '',
  agent_run_id TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE journal (
  id TEXT PRIMARY KEY,
  pattern_id TEXT,
  session_id TEXT,
  assumption TEXT NOT NULL DEFAULT '',
  failed_edge_case TEXT NOT NULL DEFAULT '',
  recurring_bug TEXT NOT NULL DEFAULT '',
  next_time TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE report (
  id TEXT PRIMARY KEY,
  generated_at TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  payload_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft',
  approval_id TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE claim (
  id TEXT PRIMARY KEY,
  report_id TEXT NOT NULL REFERENCES report(id) ON DELETE CASCADE,
  text TEXT NOT NULL,
  claimed_level TEXT NOT NULL,
  evidence_ids_json TEXT NOT NULL DEFAULT '[]',
  validation TEXT NOT NULL,
  reasons_json TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL
);

CREATE TABLE approval (
  id TEXT PRIMARY KEY,
  action TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  payload_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  requested_by TEXT NOT NULL DEFAULT '',
  actor TEXT,
  note TEXT NOT NULL DEFAULT '',
  idempotency_key TEXT NOT NULL,
  executed_ref TEXT,
  requested_at TEXT NOT NULL,
  expires_at TEXT,
  decided_at TEXT,
  executed_at TEXT
);
CREATE UNIQUE INDEX idx_approval_idempotency ON approval(idempotency_key);
CREATE INDEX idx_approval_status ON approval(status);

CREATE TABLE agent_run (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  mission_id TEXT,
  status TEXT NOT NULL DEFAULT 'queued',
  model TEXT NOT NULL DEFAULT '',
  provider TEXT NOT NULL DEFAULT '',
  prompt_version TEXT NOT NULL DEFAULT '1',
  goal TEXT NOT NULL DEFAULT '',
  state_json TEXT NOT NULL DEFAULT '{}',
  started_at TEXT,
  ended_at TEXT,
  tokens INTEGER NOT NULL DEFAULT 0,
  cost_usd REAL NOT NULL DEFAULT 0,
  error TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_run_status ON agent_run(status, started_at);

CREATE TABLE agent_message (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_run(id) ON DELETE CASCADE,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE agent_tool_call (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_run(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  arguments_json TEXT NOT NULL DEFAULT '{}',
  result_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'running',
  citations_json TEXT NOT NULL DEFAULT '[]',
  started_at TEXT NOT NULL,
  ended_at TEXT
);

CREATE TABLE agent_interrupt (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_run(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  response_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  resolved_at TEXT
);

CREATE TABLE worker_lease (
  id TEXT PRIMARY KEY,
  holder TEXT NOT NULL,
  acquired_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  renewed_at TEXT NOT NULL
);

CREATE TABLE ops_run (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  started_at TEXT NOT NULL,
  ended_at TEXT,
  status TEXT NOT NULL DEFAULT 'running',
  detail_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE audit_event (
  id TEXT PRIMARY KEY,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  detail_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX idx_audit_entity ON audit_event(entity_type, entity_id, created_at);

CREATE TABLE setting (
  key TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
