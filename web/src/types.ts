export type Profile = {
  id?: string;
  target_role: string;
  seniority: string;
  companies: string[];
  timeline_weeks: number;
  weekly_hours: number;
  language: string;
  interview_date?: string | null;
};

export type MasteryCard = {
  pattern: { id: string; name: string; family?: string; description?: string };
  score: number;
  level: string;
  evidence_count: number;
  evidence_ids: string[];
  components: { evidence_id: string; kind: string; weight: number; quality: number; contribution: number }[];
  gates: Record<string, boolean>;
  reasons: string[];
  next_review_at?: string | null;
  review_status?: string | null;
  user_confidence?: number | null;
  user_override_level?: string | null;
  note?: string;
  problems?: { id: string; title: string; difficulty: string }[];
  variants?: { id: string; surface: string }[];
};

export type MissionStep = {
  id: string;
  title: string;
  owner: string;
  status: string;
};

export type Mission = {
  id: string;
  title: string;
  goal: string;
  status: string;
  steps: MissionStep[];
  events?: any[];
  plan?: any;
};

export type Brief = {
  date: string;
  profile: Profile | null;
  plan: any;
  mission: Mission | null;
  due_reviews: any[];
  weak_patterns: MasteryCard[];
  readiness: { score: number; label: string; note?: string };
  metrics: Record<string, any>;
  catch_up: { needed: boolean; missed_days: number; message: string; expected_week?: number };
  model_configured: boolean;
};

export type SessionView = {
  session: {
    id: string;
    pattern_id: string;
    language: string;
    code: string;
    status: string;
    hints_used: number;
    tests_passed: number;
    tests_total: number;
    explanation: string;
    explanation_rubric: any;
    solution_revealed: boolean;
    started_at: string;
    time_spent_seconds: number;
  };
  problem: {
    id: string;
    title: string;
    statement: string;
    difficulty: string;
    examples: { input: string; output: string; why?: string }[];
    constraints: string[];
    starter_code: Record<string, string>;
    attribution?: string;
    license?: string;
  } | null;
  variant: { id: string; statement: string; surface: string; difficulty: string; source: string } | null;
  hints: { id: string; level: number; text: string; requested_at: string }[];
  hint_state: { next: { allowed: boolean; level?: number; label?: string; reason: string }; solution: { allowed: boolean; reason: string }; used: number[] };
  tests: { kind: string; entry?: string; cases: { name: string }[] };
};

export type TestReport = {
  ok: boolean;
  passed: number;
  total: number;
  results: { name: string; passed: boolean; expected: any; actual: any; error: string; duration_ms: number }[];
  error: string;
  timed_out: boolean;
  duration_ms: number;
};

export type Approval = {
  id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  payload: any;
  payload_hash: string;
  status: string;
  requested_by: string;
  actor?: string | null;
  note: string;
  requested_at: string;
  expires_at?: string;
  decided_at?: string;
  executed_at?: string;
  executed_ref?: string;
};

export type Report = {
  id: string;
  status: string;
  payload: any;
  payload_hash: string;
  approval_id?: string | null;
  claims?: { id: string; text: string; validation: string; reasons: string[]; claimed_level: string }[];
};

export type AgentRun = {
  id: string;
  kind: string;
  status: string;
  goal: string;
  model?: string;
  provider?: string;
  error?: string;
  summary?: string;
  started_at?: string;
  ended_at?: string;
  tokens?: number;
};

export type AgentDetail = {
  run: AgentRun;
  messages: { id: string; role: string; content: string; created_at: string }[];
  tool_calls: { id: string; name: string; status: string; arguments: any; result: any; citations: any[]; started_at: string; ended_at?: string }[];
  interrupts: { id: string; kind: string; status: string; payload: any; response: any; created_at: string }[];
};
