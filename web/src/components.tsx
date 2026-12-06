import { useEffect, useMemo, useRef, useState } from "react";
import type { Approval, MasteryCard, TestReport } from "./types";

type IconName =
  | "sun" | "map" | "code" | "grid" | "repeat" | "mic" | "chart" | "settings" | "spark"
  | "check" | "x" | "alert" | "arrow" | "clock" | "play" | "pause" | "send" | "lock"
  | "key" | "shield" | "refresh" | "moon" | "chevron" | "file" | "terminal" | "target";

const paths: Record<IconName, string> = {
  sun: "M12 4V2m0 20v-2m8-8h2M2 12h2m13.7-5.7 1.4-1.4M4.9 19.1l1.4-1.4m0-11.4L4.9 4.9m14.2 14.2-1.4-1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z",
  map: "M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2Zm0 0v14m6-12v14",
  code: "m8 8-4 4 4 4m8-8 4 4-4 4M14 5l-4 14",
  grid: "M4 4h7v7H4V4Zm9 0h7v7h-7V4ZM4 13h7v7H4v-7Zm9 0h7v7h-7v-7Z",
  repeat: "M17 2l4 4-4 4M3 11V9a4 4 0 0 1 4-4h14M7 22l-4-4 4-4m14-3v2a4 4 0 0 1-4 4H3",
  mic: "M12 4a3 3 0 0 1 3 3v4a3 3 0 0 1-6 0V7a3 3 0 0 1 3-3Zm-6 7a6 6 0 0 0 12 0M12 17v4m-3 0h6",
  chart: "M4 20V10m6 10V4m6 16v-7m4 7H2",
  settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm7.4-3a7.4 7.4 0 0 0-.1-1l2-1.6-2-3.4-2.4 1a7.5 7.5 0 0 0-1.7-1L14.8 3h-5.6l-.4 2.6a7.5 7.5 0 0 0-1.7 1l-2.4-1-2 3.4 2 1.6a7.4 7.4 0 0 0 0 2l-2 1.6 2 3.4 2.4-1a7.5 7.5 0 0 0 1.7 1l.4 2.6h5.6l.4-2.6a7.5 7.5 0 0 0 1.7-1l2.4 1 2-3.4-2-1.6c.1-.3.1-.7.1-1Z",
  spark: "m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Zm6 11 .9 2.1L21 17l-2.1.9L18 20l-.9-2.1L15 17l2.1-.9L18 14Z",
  check: "m5 12 4 4L19 6",
  x: "M6 6l12 12M18 6 6 18",
  alert: "M12 3 2 21h20L12 3Zm0 6v6m0 3v.1",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Zm0-14v5l3 2",
  play: "m8 5 11 7-11 7V5Z",
  pause: "M8 5v14M16 5v14",
  send: "m4 4 17 8-17 8 3-8-3-8Zm3 8h14",
  lock: "M6 10h12v11H6V10Zm3 0V7a3 3 0 0 1 6 0v3",
  key: "M14 7a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm-3.5 5.5L3 20v1h4v-3h2v-2h2l1.5-1.5",
  shield: "M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3Z",
  refresh: "M20 11a8 8 0 1 0-2.3 6.3M20 4v7h-7",
  moon: "M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8Z",
  chevron: "m9 6 6 6-6 6",
  file: "M6 3h8l4 4v14H6V3Zm8 0v5h5M9 13h6M9 17h6",
  terminal: "m4 5 7 7-7 7m8 0h9",
  target: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Zm0-4a6 6 0 1 0 0-12 6 6 0 0 0 0 12Zm0-4a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z",
};

export function Icon({ name, size = 18, className = "" }: { name: IconName; size?: number; className?: string }) {
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  );
}

export function Button({ children, onClick, variant = "primary", type = "button", disabled, title }: {
  children: React.ReactNode;
  onClick?: () => void;
  variant?: "primary" | "ghost" | "quiet" | "danger";
  type?: "button" | "submit";
  disabled?: boolean;
  title?: string;
}) {
  return (
    <button className={`btn btn-${variant}`} type={type} onClick={onClick} disabled={disabled} title={title}>
      {children}
    </button>
  );
}

export function Pill({ children, tone = "" }: { children: React.ReactNode; tone?: string }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}

export function Card({ children, className = "", as = "div" }: { children: React.ReactNode; className?: string; as?: "div" | "section" | "article" }) {
  const Tag = as;
  return <Tag className={`card ${className}`}>{children}</Tag>;
}

export function SectionHead({ eyebrow, title, aside }: { eyebrow?: string; title: string; aside?: React.ReactNode }) {
  return (
    <div className="section-head">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h2>{title}</h2>
      </div>
      {aside && <div className="section-aside">{aside}</div>}
    </div>
  );
}

export function Empty({ title, children, action }: { title: string; children?: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="empty">
      <div className="empty-mark"><Icon name="spark" size={26} /></div>
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

export function Spinner({ label = "Loading" }: { label?: string }) {
  return <div className="spinner" role="status"><span className="spinner-dot" />{label}…</div>;
}

export function ErrorBox({ message }: { message: string }) {
  return <div className="error-box" role="alert"><Icon name="alert" size={16} /> {message}</div>;
}

export function Toast({ message, onDone }: { message: string; onDone: () => void }) {
  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(onDone, 4000);
    return () => window.clearTimeout(timer);
  }, [message, onDone]);
  if (!message) return null;
  return <div className="toast" role="status">{message}</div>;
}

export function Metric({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <div className="metric">
      <div className="metric-value">{value}</div>
      <div className="metric-label">{label}</div>
      {hint && <div className="metric-hint">{hint}</div>}
    </div>
  );
}

const LEVEL_TONE: Record<string, string> = {
  untested: "",
  learning: "warn",
  practiced: "info",
  transferred: "good",
  mastered: "good",
};

export function MasteryBadge({ level, score }: { level: string; score?: number }) {
  return (
    <span className={`mastery ${LEVEL_TONE[level] || ""}`}>
      <Icon name={level === "mastered" ? "check" : level === "untested" ? "lock" : "target"} size={13} />
      {level}{score !== undefined ? ` · ${Math.round(score * 100)}%` : ""}
    </span>
  );
}

export function MasteryCard({ card }: { card: MasteryCard }) {
  return (
    <Card className="mastery-card">
      <div className="mastery-card-head">
        <div>
          <div className="eyebrow">{card.pattern.family || "pattern"}</div>
          <h3>{card.pattern.name}</h3>
        </div>
        <MasteryBadge level={card.level} score={card.score} />
      </div>
      <div className="bar"><span style={{ width: `${Math.round(card.score * 100)}%` }} /></div>
      <div className="mastery-gates">
        {Object.entries(card.gates).map(([key, passed]) => (
          <span key={key} className={passed ? "gate on" : "gate"}>
            <Icon name={passed ? "check" : "lock"} size={12} />{key.replace(/_/g, " ")}
          </span>
        ))}
      </div>
      <div className="muted small">{card.evidence_count} evidence item(s){card.next_review_at ? ` · review ${new Date(card.next_review_at).toLocaleDateString()}` : ""}</div>
      {(card.user_confidence || card.user_override_level) && (
        <div className="muted small">
          your read: {card.user_confidence ? `confidence ${card.user_confidence}/5` : "no confidence"}
          {card.user_override_level ? ` · override ${card.user_override_level}` : ""}
        </div>
      )}
      {card.reasons.length > 0 && <ul className="reasons">{card.reasons.slice(0, 3).map((reason) => <li key={reason}>{reason}</li>)}</ul>}
    </Card>
  );
}

export function HintLadder({ state, hints, onRequest, onReveal, busy }: {
  state: SessionViewHintState;
  hints: { id: string; level: number; text: string }[];
  onRequest: () => void;
  onReveal: () => void;
  busy: boolean;
}) {
  const labels: Record<number, string> = { 1: "Nudge", 2: "Structure", 3: "Outline" };
  return (
    <div className="hint-ladder">
      <div className="hint-rungs">
        {[1, 2, 3].map((level) => {
          const used = state.used.includes(level);
          const locked = !used && (state.next.level !== level || !state.next.allowed);
          return (
            <div key={level} className={`rung ${used ? "used" : ""} ${locked ? "locked" : ""}`}>
              <div className="rung-head">
                <span className="rung-level">{level}</span>
                <strong>{labels[level]}</strong>
                {used ? <Icon name="check" size={14} /> : locked ? <Icon name="lock" size={14} /> : <Icon name="play" size={14} />}
              </div>
              {locked && state.next.level === level && <div className="rung-reason">{state.next.reason}</div>}
            </div>
          );
        })}
      </div>
      <div className="hint-actions">
        <Button onClick={onRequest} disabled={busy || !state.next.allowed} variant="ghost">
          {state.next.allowed ? `Request ${labels[state.next.level || 1]}` : "No hint available"}
        </Button>
        <Button onClick={onReveal} disabled={busy || !state.solution.allowed} variant="quiet" title={state.solution.reason}>
          Reveal solution
        </Button>
      </div>
      <p className="muted small">Hints are counted across sessions; more than two hints caps the level at practiced. Solution reveal removes independent credit.</p>
      <div className="hint-transcript">
        {hints.length === 0 && <p className="muted small">No hints yet. Try the problem first.</p>}
        {hints.map((hint) => (
          <div key={hint.id} className="hint-item">
            <Pill tone="warn">level {hint.level}</Pill>
            <p>{hint.text}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

export type SessionViewHintState = {
  next: { allowed: boolean; level?: number; label?: string; reason: string };
  solution: { allowed: boolean; reason: string };
  used: number[];
};

export function TestResults({ report }: { report: TestReport | null }) {
  if (!report) return null;
  return (
    <div className="test-results" aria-live="polite">
      <div className={`test-summary ${report.ok ? "ok" : "bad"}`}>
        <Icon name={report.ok ? "check" : "x"} size={15} />
        {report.passed}/{report.total} passing · {report.duration_ms}ms
        {report.timed_out && <Pill tone="bad">timed out</Pill>}
      </div>
      {report.error && <ErrorBox message={report.error} />}
      <div className="test-cases">
        {report.results.map((result) => (
          <details key={result.name} className={`test-case ${result.passed ? "ok" : "bad"}`}>
            <summary>
              <Icon name={result.passed ? "check" : "x"} size={13} />
              <span>{result.name}</span>
              <span className="muted small">{result.duration_ms}ms</span>
            </summary>
            {!result.passed && (
              <div className="test-detail">
                {result.error && <p className="error-text">{result.error}</p>}
                <div><span className="muted">expected</span><pre>{JSON.stringify(result.expected)}</pre></div>
                <div><span className="muted">actual</span><pre>{JSON.stringify(result.actual)}</pre></div>
              </div>
            )}
          </details>
        ))}
      </div>
    </div>
  );
}

export function CodeEditor({ value, onChange, language, onSubmit, placeholder, onPaste }: {
  value: string;
  onChange: (value: string) => void;
  language: string;
  onSubmit?: () => void;
  placeholder?: string;
  onPaste?: () => void;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);
  const lines = value.split("\n").length;
  return (
    <div className="editor">
      <div className="editor-bar">
        <span className="editor-lang"><Icon name="terminal" size={13} /> {language}</span>
        <span className="muted small">{lines} lines</span>
      </div>
      <div className="editor-body">
        <div className="gutter" aria-hidden="true">
          {Array.from({ length: Math.max(lines, 12) }, (_, index) => <span key={index}>{index + 1}</span>)}
        </div>
        <textarea
          ref={ref}
          spellCheck={false}
          value={value}
          placeholder={placeholder}
          onChange={(event) => onChange(event.target.value)}
          onPaste={onPaste}
          onKeyDown={(event) => {
            if (event.key === "Tab") {
              event.preventDefault();
              const target = event.currentTarget;
              const start = target.selectionStart;
              const next = value.slice(0, start) + "    " + value.slice(target.selectionEnd);
              onChange(next);
              requestAnimationFrame(() => {
                target.selectionStart = target.selectionEnd = start + 4;
              });
            }
            if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && onSubmit) {
              event.preventDefault();
              onSubmit();
            }
          }}
          aria-label="Code editor"
        />
      </div>
    </div>
  );
}

export function Timer({ startedAt }: { startedAt: string }) {
  const [now, setNow] = useState(Date.now());
  const [paused, setPaused] = useState(false);
  const [pausedAt, setPausedAt] = useState<number | null>(null);
  useEffect(() => {
    if (paused) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [paused]);
  const start = new Date(startedAt).getTime();
  const elapsed = Math.max(0, Math.floor(((pausedAt ?? now) - start) / 1000));
  const minutes = String(Math.floor(elapsed / 60)).padStart(2, "0");
  const seconds = String(elapsed % 60).padStart(2, "0");
  return (
    <span className="timer">
      <Icon name="clock" size={14} /> {minutes}:{seconds}
      <button className="icon-btn" onClick={() => { if (paused) { setPaused(false); setPausedAt(null); } else { setPaused(true); setPausedAt(Date.now()); } }} aria-label={paused ? "Resume timer" : "Pause timer"}>
        <Icon name={paused ? "play" : "pause"} size={13} />
      </button>
    </span>
  );
}

export function Prose({ text }: { text: string }) {
  const blocks = useMemo(() => (text || "").split(/\n{2,}/), [text]);
  return (
    <div className="prose">
      {blocks.map((block, index) => (
        <p key={index}>{renderInline(block)}</p>
      ))}
    </div>
  );
}

function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(/(`[^`]+`)/g);
  return parts.map((part, index) => {
    if (part.startsWith("`") && part.endsWith("`") && part.length > 1) {
      return <code key={index}>{part.slice(1, -1)}</code>;
    }
    return <span key={index}>{part}</span>;
  });
}

export function flatten(value: any, prefix = ""): { key: string; value: string }[] {
  if (value === null || value === undefined) return [{ key: prefix || "value", value: "—" }];
  if (Array.isArray(value)) {
    return value.flatMap((item, index) => flatten(item, `${prefix}[${index}]`));
  }
  if (typeof value === "object") {
    return Object.entries(value).flatMap(([key, item]) => flatten(item, prefix ? `${prefix}.${key}` : key));
  }
  return [{ key: prefix || "value", value: String(value) }];
}

export function ApprovalCard({ approval, onDecide, onExecute, busy }: {
  approval: Approval;
  onDecide: (decision: "approved" | "rejected") => void;
  onExecute: () => void;
  busy: boolean;
}) {
  const expired = approval.expires_at ? new Date(approval.expires_at).getTime() < Date.now() : false;
  const rows = flatten(approval.payload);
  return (
    <Card className="approval-card">
      <div className="approval-head">
        <div>
          <div className="eyebrow">approval · {approval.action}</div>
          <h3>{approval.action === "report.export" ? "Export mastery report" : approval.action}</h3>
        </div>
        <Pill tone={approval.status === "approved" ? "good" : approval.status === "rejected" ? "bad" : approval.status === "executed" ? "info" : "warn"}>{approval.status}</Pill>
      </div>
      {expired && approval.status === "pending" && <ErrorBox message="This approval expired. Request a new one." />}
      <table className="payload-table">
        <tbody>
          {rows.map((row) => (
            <tr key={row.key}><th>{row.key}</th><td>{row.value}</td></tr>
          ))}
        </tbody>
      </table>
      <div className="hash-line"><Icon name="shield" size={13} /> <code>{approval.payload_hash}</code></div>
      <div className="muted small">Requested by {approval.requested_by} at {new Date(approval.requested_at).toLocaleString()}{approval.expires_at ? ` · expires ${new Date(approval.expires_at).toLocaleString()}` : ""}</div>
      {approval.status === "pending" && (
        <div className="row-actions">
          <Button onClick={() => onDecide("approved")} disabled={busy || expired}>Approve exact payload</Button>
          <Button variant="danger" onClick={() => onDecide("rejected")} disabled={busy}>Reject</Button>
        </div>
      )}
      {approval.status === "approved" && (
        <div className="row-actions">
          <Button onClick={onExecute} disabled={busy || expired}>Execute once</Button>
        </div>
      )}
      {approval.executed_ref && <div className="muted small">Executed: {approval.executed_ref}</div>}
      <details className="raw"><summary>Raw payload</summary><pre>{JSON.stringify(approval, null, 2)}</pre></details>
    </Card>
  );
}
