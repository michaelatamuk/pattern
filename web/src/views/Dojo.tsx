import { useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, CodeEditor, Empty, ErrorBox, Icon, Pill, Prose, SectionHead, Spinner, TestResults } from "../components";
import { useApi } from "../hooks";
import type { TestReport } from "../types";

/**
 * Socratic Dojo: one question, one action, then the next piece of the problem.
 * The server owns step order and correctness; this view only renders state.
 */

type Step = {
  id: "goal" | "invariant" | "move" | "explain";
  label: string;
  type: "text" | "choice" | "pointer" | "texts";
  prompt: string;
  passed: boolean;
  feedback: string;
  answer: any;
  spec: any;
};

type Dojo = {
  steps: Step[];
  next: string | null;
  done: boolean;
  passed: number;
  total: number;
  score: number;
  visual: { kind?: string; values?: (string | number)[]; lo?: number; hi?: number; target?: number | null; label?: string };
  hook: string;
  full_problem: string;
};

type State = {
  session: any;
  problem: any;
  variant: any;
  dojo: Dojo | null;
  tests: { kind: string; entry?: string; cases: { name: string }[] };
  hint_state: any;
  hints: { id: string; level: number; text: string }[];
  elapsed_seconds: number;
};

const LABELS: Record<string, string> = { goal: "Goal", invariant: "Check", move: "Move", explain: "Explain" };

export function DojoView({ sessionId, onExit, onRestart, notify }: {
  sessionId: string;
  onExit: () => void;
  onRestart: (newSessionId: string) => void;
  notify: (message: string) => void;
}) {
  const state = useApi<State>(`/api/dojo/${sessionId}`);
  const [draft, setDraft] = useState<any>("");
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState<"dojo" | "code" | "proof">("dojo");
  const [code, setCode] = useState("");
  const [report, setReport] = useState<TestReport | null>(null);

  const dojo = state.data?.dojo;
  const session = state.data?.session;

  useEffect(() => {
    if (!state.data) return;
    const language = session?.language || "python";
    const codes = state.data.problem?.starter_code || {};
    const scaffold = codes[`scaffold_${language}`] || codes[language] || "";
    if (!code) setCode(session?.code || scaffold);
  }, [state.data]);

  useEffect(() => {
    if (dojo?.next === "explain" && stage === "dojo") setStage("code");
  }, [dojo?.next, stage]);

  useEffect(() => {
    if (dojo?.done && stage === "dojo") setStage("code");
  }, [dojo?.done]);

  const current: Step | undefined = useMemo(
    () => dojo?.steps.find((step) => step.id === dojo.next),
    [dojo],
  );

  useEffect(() => {
    setDraft("");
    setFeedback(null);
    if (current?.id === "explain") setDraft(["", "", ""]);
  }, [current?.id]);

  const submit = async (value: any) => {    if (!current) return;
    setBusy(true);
    try {
      const result = await api.post<any>(`/api/dojo/${sessionId}/answer`, {
        step: current.id,
        answer: value,
      });
      const row = result.result;
      setFeedback({ ok: row.passed, text: row.feedback });
      state.setData(result.state);
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const runTests = async () => {
    setBusy(true);
    try {
      const result = await api.post<TestReport>(`/api/sessions/${sessionId}/tests`, { code });
      setReport(result);
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const askHint = async () => {
    setBusy(true);
    try {
      const result = await api.post<any>(`/api/sessions/${sessionId}/hints`);
      if (!result.allowed) notify(result.reason || "No hint is available right now.");
      state.reload();
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const restart = async () => {    if (!state.data) return;
    setBusy(true);
    try {
      const data = await api.post<any>("/api/sessions", {
        problem_id: state.data.problem?.id || "",
        variant_id: state.data.variant?.id || "",
      });
      onRestart(data.session.id);
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (state.loading && !state.data) return <Spinner label="Opening the dojo" />;
  if (state.errorStatus === 404) {
    return (
      <Card>
        <Empty
          title="That session is gone"
          action={<Button onClick={onExit}>Start today's</Button>}
        >
          It was cleared from local data. Your evidence, reviews and reports are unaffected.
        </Empty>
      </Card>
    );
  }
  if (state.error) return <ErrorBox message={state.error} />;
  if (!state.data) return null;
  if (!dojo) {
    return (
      <Card>
        <Empty title="Practice isn't available for this problem yet" action={<Button onClick={onExit}>Back to practice</Button>}>
          This problem is served by the simpler practice view.
        </Empty>
      </Card>
    );
  }

  const elapsed = state.data.elapsed_seconds;

  return (
    <div className="dojo">
      <header className="dojo-head">
        <div className="dojo-dots" aria-label={`${dojo.passed} of ${dojo.total} steps`}>
          {dojo.steps.map((step) => (
            <span
              key={step.id}
              className={`dojo-dot ${step.passed ? "done" : ""} ${step.id === dojo.next ? "now" : ""}`}
              title={LABELS[step.id]}
            >
              {step.passed ? <Icon name="check" size={11} /> : null}
            </span>
          ))}
        </div>
        <div className="dojo-meta">
          <Pill tone="info">{session?.pattern_id}</Pill>
          <span className="timer"><Icon name="clock" size={13} /> {format(elapsed)}</span>
          <Pill tone={session?.hints_used ? "warn" : ""}>
            {session?.hints_used === 0
              ? "no hints"
              : session?.hints_used === 1
                ? "1 hint"
                : `${session?.hints_used} hints`}
          </Pill>
          <Button variant="quiet" onClick={restart} disabled={busy}>Start over</Button>
        </div>
      </header>

      <h1 className="dojo-title">{state.data.problem?.title || state.data.variant?.surface || "Practice"}</h1>
      <p className="dojo-hook">{dojo.hook}</p>
      <p className="muted small">Four short questions, then code. This is not an exam — a wrong answer teaches.</p>

      {current?.id === "goal" && (
        <Card className="dojo-task">
          <div className="dojo-step-label">The task</div>
          <Prose text={state.data.variant?.statement || state.data.problem?.statement || ""} />
        </Card>
      )}

      {stage === "dojo" && current && current.id !== "explain" && (
        <Card className="dojo-card">
          <div className="dojo-step-label">{LABELS[current.id]} · step {dojo.passed + 1} of {dojo.total}</div>
          <h2 className="dojo-prompt">{current.prompt}</h2>
          {current.spec?.why && <p className="dojo-why">{current.spec.why}</p>}
          <Visual visual={dojo.visual} />
          {current.type === "text" && (
            <div className="stack-sm">
              <div className="dojo-input">
                <input
                  autoFocus
                  value={draft || ""}
                  onChange={(event) => setDraft(event.target.value)}
                  onKeyDown={(event) => { if (event.key === "Enter" && String(draft).trim()) submit(draft); }}
                  placeholder={current.spec?.example ? `e.g. ${current.spec.example}` : "One sentence…"}
                  aria-label={current.prompt}
                />
                <Button onClick={() => submit(draft)} disabled={busy || !String(draft).trim()}>Check</Button>
              </div>
              <div className="row-actions">
                <Button
                  variant="quiet"
                  onClick={() => setDraft(current.spec?.example || "")}
                  disabled={busy || !current.spec?.example}
                >
                  Use the example
                </Button>
                <span className="muted small">Write it in your own words, or start from the example.</span>
              </div>
            </div>
          )}
          {current.type === "text" && current.spec?.example && (
            <div className="dojo-example">
              <span>Example answer</span>
              <em>{current.spec.example}</em>
            </div>
          )}
          {current.type === "choice" && (
            <div className="dojo-options">
              {(current.spec?.options || []).map((option: string, index: number) => (
                <button
                  key={index}
                  aria-label={option}
                  className="dojo-option"
                  onClick={() => submit(index)}
                  disabled={busy}
                >
                  <span className="dojo-option-key" aria-hidden="true">{String.fromCharCode(65 + index)}</span>
                  {option}
                </button>
              ))}
            </div>
          )}
          {current.type === "pointer" && (
            <PointerControls visual={dojo.visual} busy={busy} onAnswer={submit} />
          )}
          <Feedback feedback={feedback} />
          <HintPanel hints={state.data.hints} onAsk={askHint} busy={busy} />
        </Card>
      )}

      {(stage === "code" || stage === "proof") && (
        <Card className="dojo-card">
          <SectionHead
            eyebrow="now the code"
            title={report?.ok ? "Tests pass. Explain why." : "Write the function"}
            aside={report ? <Pill tone={report.ok ? "good" : "warn"}>{report.passed}/{report.total}</Pill> : undefined}
          />
          <p className="muted small">
            Fill the <code># TODO</code> lines inside <code>{state.data.tests.entry || "the function"}</code>.
            Ctrl+Enter runs the tests; a failing case shows what it expected.
          </p>
          <CodeEditor value={code} onChange={setCode} language={session?.language || "python"} onSubmit={runTests} onPaste={() => undefined} placeholder="Ctrl+Enter runs tests" />
          <div className="row-actions">
            <Button onClick={runTests} disabled={busy}><Icon name="play" size={14} /> Run tests</Button>
            <Button variant="quiet" onClick={() => {
              const language = session?.language || "python";
              const codes = state.data?.problem?.starter_code || {};
              setCode(codes[`scaffold_${language}`] || codes[language] || "");
              setReport(null);
            }}>
              Reset to starter
            </Button>
            <Button variant="quiet" onClick={() => setStage("dojo")}>Back to the questions</Button>
            {report?.ok && (
              <Button variant="ghost" onClick={() => setStage("proof")}>
                Finish the proof step
              </Button>
            )}
          </div>
          {report && !report.ok && /SyntaxError|IndentationError/.test(report.error || "") && (
            <div className="notice">
              <Icon name="alert" size={15} />
              <div>
                Python could not parse the file, so the tests did not run. Fix the syntax first;
                this problem expects a function, not a print loop.
              </div>
            </div>
          )}
          <TestResults report={report} />
          <HintPanel hints={state.data.hints} onAsk={askHint} busy={busy} />
          <details className="dojo-full">
            <summary>Reveal the full problem text</summary>
            <p>{dojo.full_problem || state.data.problem?.statement}</p>
          </details>
        </Card>
      )}

      {stage === "proof" && (
        <ProofStage
          dojo={dojo}
          sessionId={sessionId}
          onDone={() => { notify("Session recorded as evidence."); onExit(); }}
          notify={notify}
          busy={busy}
          setBusy={setBusy}
        />
      )}
    </div>
  );
}

function ProofStage({ dojo, sessionId, onDone, notify, busy, setBusy }: {
  dojo: Dojo;
  sessionId: string;
  onDone: () => void;
  notify: (message: string) => void;
  busy: boolean;
  setBusy: (value: boolean) => void;
}) {
  const explain = dojo.steps.find((step) => step.id === "explain");
  const [answers, setAnswers] = useState<string[]>(["", "", ""]);
  const prompts = explain?.spec?.prompts || [];
  const [finished, setFinished] = useState<any>(null);

  const submitProof = async () => {
    setBusy(true);
    try {
      const result = await api.post<any>(`/api/dojo/${sessionId}/answer`, {
        step: "explain",
        answer: answers,
      });
      if (result.result.passed) {
        notify("Proof accepted.");
        await api.post<any>(`/api/sessions/${sessionId}/explanation`, {
          explanation: `${answers.filter(Boolean).join(" ")} Implementation: see the submitted code.`,
          counterfactual: "",
        });
        const finish = await api.post<any>(`/api/sessions/${sessionId}/finish`, { complexity: answers[1] || "" });
        setFinished(finish);
      } else {
        notify(result.result.feedback);
      }
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (finished) {
    const mastery = finished.mastery || {};
    return (
      <Card className="dojo-card proof-card">
        <div className="proof-mark"><Icon name="check" size={26} /></div>
        <h2>Proof recorded</h2>
        <p className="muted">Level: {mastery.level} · score {Math.round((mastery.score || 0) * 100)}% · next review in {finished.review?.interval_days ?? "—"} day(s).</p>
        <div className="mastery-gates">
          {Object.entries(mastery.gates || {}).map(([key, passed]) => (
            <span key={key} className={passed ? "gate on" : "gate"}><Icon name={passed ? "check" : "lock"} size={12} />{key.replace(/_/g, " ")}</span>
          ))}
        </div>
        <div className="row-actions">
          <Button onClick={onDone}>Done</Button>
        </div>
      </Card>
    );
  }

  return (
    <Card className="dojo-card">
      <div className="dojo-step-label">Proof · three short answers</div>
      <div className="proof-prompts">
        {prompts.map((prompt: any, index: number) => (
          <label key={index} className="proof-prompt">
            <span>{prompt.q}</span>
            <input
              value={answers[index] || ""}
              onChange={(event) => {
                const next = [...answers];
                next[index] = event.target.value;
                setAnswers(next);
              }}
              placeholder="One line…"
            />
          </label>
        ))}
      </div>
      <Button onClick={submitProof} disabled={busy}>Record proof</Button>
    </Card>
  );
}

function Visual({ visual }: { visual: Dojo["visual"] }) {
  if (!visual?.values?.length) return null;
  const lo = visual.lo ?? 0;
  const hi = visual.hi ?? visual.values.length - 1;
  return (
    <div className="strip" role="img" aria-label={visual.label || "array"}>
      <div className="strip-cells">
        {visual.values.map((value, index) => {
          const inWindow = index >= lo && index <= hi;
          return (
            <div key={index} className={`strip-cell ${inWindow ? "in" : "out"} ${index === lo ? "lo" : ""} ${index === hi ? "hi" : ""}`}>
              <span className="strip-value">{value}</span>
              <span className="strip-index">{index}</span>
              {index === lo && <span className="strip-marker">left</span>}
              {index === hi && index !== lo && <span className="strip-marker hi">right</span>}
            </div>
          );
        })}
      </div>
      {visual.label && <div className="strip-label">{visual.label}</div>}
    </div>
  );
}

function PointerControls({ visual, busy, onAnswer }: {
  visual: Dojo["visual"];
  busy: boolean;
  onAnswer: (value: string) => void;
}) {
  const values = visual.values || [];
  const lo = visual.lo ?? 0;
  const hi = visual.hi ?? values.length - 1;
  return (
    <div className="pointer-controls">
      <p className="muted small">
        Each move drops one end of the window. Drop the one that cannot be part of the answer.
      </p>
      <div className="row-actions">
        <button className="pointer-btn" onClick={() => onAnswer("left")} disabled={busy}>
          Drop left ({values[lo]})
        </button>
        <button className="pointer-btn" onClick={() => onAnswer("right")} disabled={busy}>
          Drop right ({values[hi]})
        </button>
        <button className="pointer-btn quiet" onClick={() => onAnswer("both")} disabled={busy}>Drop both</button>
      </div>
    </div>
  );
}

function HintPanel({ hints, onAsk, busy }: {
  hints: { id: string; level: number; text: string }[];
  onAsk: () => void;
  busy: boolean;
}) {
  return (
    <div className="hint-panel">
      <div className="row-actions">
        <Button variant="quiet" onClick={onAsk} disabled={busy}>Need a hint?</Button>
      </div>
      {hints.length > 0 && (
        <div className="hint-transcript">
          {hints.map((hint) => (
            <div key={hint.id} className="hint-item">
              <Pill tone="warn">hint {hint.level}</Pill>
              <p>{hint.text}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function Feedback({ feedback }: { feedback: { ok: boolean; text: string } | null }) {  if (!feedback) return null;
  return (
    <div className={`dojo-feedback ${feedback.ok ? "ok" : "bad"}`} role="status">
      <Icon name={feedback.ok ? "check" : "alert"} size={15} />
      <span>{feedback.text}</span>
    </div>
  );
}

function format(seconds: number): string {
  const safe = Math.max(0, seconds || 0);
  return `${String(Math.floor(safe / 60)).padStart(2, "0")}:${String(safe % 60).padStart(2, "0")}`;
}
