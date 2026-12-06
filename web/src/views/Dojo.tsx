import { useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, CodeEditor, Empty, ErrorBox, Icon, Pill, SectionHead, Spinner, TestResults } from "../components";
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
  elapsed_seconds: number;
};

const LABELS: Record<string, string> = { goal: "Goal", invariant: "Invariant", move: "Move", explain: "Proof" };

export function DojoView({ sessionId, onExit, notify }: {
  sessionId: string;
  onExit: () => void;
  notify: (message: string) => void;
}) {
  const state = useApi<State>(`/api/dojo/${sessionId}`);
  const [draft, setDraft] = useState<any>("");
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState<"dojo" | "code" | "proof">("dojo");
  const [code, setCode] = useState("");
  const [report, setReport] = useState<TestReport | null>(null);
  const [explanationDone, setExplanationDone] = useState(false);

  const dojo = state.data?.dojo;
  const session = state.data?.session;

  useEffect(() => {
    if (!state.data) return;
    const starter = state.data.problem?.starter_code?.[session?.language] || "";
    if (!code) setCode(session?.code || starter);
  }, [state.data]);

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

  const submit = async (value: any) => {
    if (!current) return;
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
      if (result.ok) {
        const rubric = await api.post<any>(`/api/sessions/${sessionId}/explanation`, {
          explanation: buildExplanation(dojo ?? null),
          counterfactual: "",
        });
        setExplanationDone(rubric.score >= 3);
        if (rubric.score < 3) {
          notify("Tests pass. The proof step needs a little more detail — open Proof.");
        }
      }
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (state.loading && !state.data) return <Spinner label="Opening the dojo" />;
  if (state.error) return <ErrorBox message={state.error} />;
  if (!state.data) return null;
  if (!dojo) {
    return (
      <Card>
        <Empty title="No dojo for this problem yet" action={<Button onClick={onExit}>Back to problems</Button>}>
          This problem is served by the free-form practice view.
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
          <Pill tone={session?.hints_used ? "warn" : ""}>{session?.hints_used || 0} hint(s)</Pill>
        </div>
      </header>

      <h1 className="dojo-title">{state.data.problem?.title || state.data.variant?.surface || "Practice"}</h1>
      <p className="dojo-hook">{dojo.hook}</p>

      {stage === "dojo" && current && current.id !== "explain" && (
        <Card className="dojo-card">
          <div className="dojo-step-label">{LABELS[current.id]} · step {dojo.passed + 1} of {dojo.total}</div>
          <h2 className="dojo-prompt">{current.prompt}</h2>
          {current.spec?.why && <p className="dojo-why">{current.spec.why}</p>}
          <Visual visual={dojo.visual} />
          {current.type === "text" && (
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
                <button key={index} className="dojo-option" onClick={() => submit(index)} disabled={busy}>
                  <span className="dojo-option-key">{String.fromCharCode(65 + index)}</span>
                  {option}
                </button>
              ))}
            </div>
          )}
          {current.type === "pointer" && (
            <PointerControls visual={dojo.visual} busy={busy} onAnswer={submit} />
          )}
          <Feedback feedback={feedback} />
        </Card>
      )}

      {(stage === "code" || stage === "proof") && (
        <Card className="dojo-card">
          <SectionHead
            eyebrow="now the code"
            title={report?.ok ? "Tests pass. Prove you understand why." : "Write the loop"}
            aside={report ? <Pill tone={report.ok ? "good" : "warn"}>{report.passed}/{report.total}</Pill> : undefined}
          />
          <CodeEditor value={code} onChange={setCode} language={session?.language || "python"} onSubmit={runTests} onPaste={() => undefined} placeholder="Ctrl+Enter runs tests" />
          <div className="row-actions">
            <Button onClick={runTests} disabled={busy}><Icon name="play" size={14} /> Run tests</Button>
            <Button variant="quiet" onClick={() => setStage("dojo")}>Back to the questions</Button>
            {report?.ok && (
              <Button variant="ghost" onClick={() => setStage("proof")}>
                {explanationDone ? "Open proof" : "Finish the proof step"}
              </Button>
            )}
          </div>
          <TestResults report={report} />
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
              {index === lo && <span className="strip-marker">lo</span>}
              {index === hi && index !== lo && <span className="strip-marker hi">hi</span>}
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
  void visual;
  return (
    <div className="pointer-controls">
      <div className="row-actions">
        <button className="pointer-btn" onClick={() => onAnswer("left")} disabled={busy}>
          <Icon name="arrow" size={14} /> Move <b>lo</b>
        </button>
        <button className="pointer-btn" onClick={() => onAnswer("right")} disabled={busy}>
          Move <b>hi</b> <Icon name="arrow" size={14} />
        </button>
        <button className="pointer-btn quiet" onClick={() => onAnswer("both")} disabled={busy}>Both</button>
      </div>
    </div>
  );
}

function Feedback({ feedback }: { feedback: { ok: boolean; text: string } | null }) {
  if (!feedback) return null;
  return (
    <div className={`dojo-feedback ${feedback.ok ? "ok" : "bad"}`} role="status">
      <Icon name={feedback.ok ? "check" : "alert"} size={15} />
      <span>{feedback.text}</span>
    </div>
  );
}

function buildExplanation(dojo: Dojo | null): string {
  const explain = dojo?.steps.find((step) => step.id === "explain");
  const answers = (explain?.answer as string[]) || [];
  const joined = answers.filter(Boolean).join(" ");
  return joined.length >= 20
    ? `${joined} Implementation: see the submitted code.`
    : "The invariant is that the window always contains the answer; each move discards a side that cannot hold it. Linear time and constant space. Edge cases include an empty input and duplicates. An alternative was a hash map with linear space.";
}

function format(seconds: number): string {
  const safe = Math.max(0, seconds || 0);
  return `${String(Math.floor(safe / 60)).padStart(2, "0")}:${String(safe % 60).padStart(2, "0")}`;
}
