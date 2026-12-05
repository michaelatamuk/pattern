import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import {
  Button, Card, CodeEditor, ErrorBox, HintLadder, Icon, MasteryBadge, Pill, Prose,
  SectionHead, Spinner, TestResults, Timer,
} from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import type { SessionView, TestReport } from "../types";

type FinishResult = {
  session: any;
  evidence: any[];
  mastery: any;
  review: any;
};

export function PracticeView({ id, notify }: { id?: string; notify: (message: string) => void }) {
  const [sessionId, setSessionId] = useState<string | null>(id || localStorage.getItem("pattern-session"));
  const session = useApi<SessionView>(sessionId ? `/api/sessions/${sessionId}` : null);
  const problems = useApi<{ problems: any[] }>(sessionId ? null : "/api/problems?pattern_id=two-pointers");
  const [code, setCode] = useState("");
  const [pasted, setPasted] = useState(false);
  const [tab, setTab] = useState<"tests" | "hints" | "explanation">("tests");
  const [report, setReport] = useState<TestReport | null>(null);
  const [customCases, setCustomCases] = useState("");
  const [rubric, setRubric] = useState<any>(null);
  const [explanation, setExplanation] = useState("");
  const [counterfactual, setCounterfactual] = useState("");
  const [complexity, setComplexity] = useState("");
  const [busy, setBusy] = useState(false);
  const [finish, setFinish] = useState<FinishResult | null>(null);

  useEffect(() => {
    if (sessionId) localStorage.setItem("pattern-session", sessionId);
  }, [sessionId]);

  useEffect(() => {
    if (!session.data) return;
    const starter = session.data.problem?.starter_code?.[session.data.session.language] || "";
    if (!code && !session.data.session.code) setCode(starter);
    if (!code && session.data.session.code) setCode(session.data.session.code);
    if (session.data.session.explanation) setExplanation(session.data.session.explanation);
    if (session.data.session.explanation_rubric?.score !== undefined) setRubric(session.data.session.explanation_rubric);
  }, [session.data]);

  const start = async (problemId = "") => {
    setBusy(true);
    try {
      const data = await api.post<SessionView>("/api/sessions", { problem_id: problemId });
      setSessionId(data.session.id);
      navigate(`/practice/${data.session.id}`);
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const runTests = async () => {
    if (!sessionId) return;
    setBusy(true);
    try {
      let custom: any[] = [];
      if (customCases.trim()) {
        const parsed = JSON.parse(customCases);
        if (!Array.isArray(parsed)) throw new Error("Custom cases must be a JSON array.");
        custom = parsed;
      }
      const result = await api.post<TestReport>(`/api/sessions/${sessionId}/tests`, { code, pasted, custom_cases: custom });
      setReport(result);
      setTab("tests");
      session.reload();
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const requestHint = async () => {
    if (!sessionId) return;
    setBusy(true);
    try {
      const result = await api.post<{ allowed: boolean; reason?: string }>(`/api/sessions/${sessionId}/hints`);
      if (!result.allowed) notify(result.reason || "No hint available.");
      session.reload();
      setTab("hints");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const reveal = async () => {
    if (!sessionId) return;
    if (!window.confirm("Revealing the solution removes independent and explanation credit for this session. Continue?")) return;
    setBusy(true);
    try {
      const result = await api.post<{ allowed: boolean; reason?: string; solution?: string }>(`/api/sessions/${sessionId}/reveal`);
      if (!result.allowed) notify(result.reason || "Not available.");
      else notify("Solution revealed. This session cannot earn independent credit.");
      session.reload();
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const scoreExplanation = async () => {
    if (!sessionId) return;
    setBusy(true);
    try {
      const result = await api.post<any>(`/api/sessions/${sessionId}/explanation`, { explanation, counterfactual });
      setRubric(result);
      session.reload();
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const finishSession = async () => {
    if (!sessionId) return;
    setBusy(true);
    try {
      const result = await api.post<FinishResult>(`/api/sessions/${sessionId}/finish`, { complexity });
      setFinish(result);
      localStorage.removeItem("pattern-session");
      notify("Session recorded as evidence.");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (!sessionId) {
    return (
      <div className="stack">
        <div className="hero">
          <div>
            <div className="eyebrow">practice</div>
            <h1>One problem, one invariant</h1>
            <p className="lede">Pattern picks the next problem from your plan. Hints are level-locked; tests are deterministic.</p>
          </div>
          <Button onClick={() => start()} disabled={busy}><Icon name="play" size={14} /> Start recommended</Button>
        </div>
        {problems.loading && <Spinner label="Loading problems" />}
        {problems.error && <ErrorBox message={problems.error} />}
        <div className="problem-grid">
          {problems.data?.problems?.map((problem) => (
            <Card key={problem.id} className="problem-card">
              <div className="eyebrow">{problem.difficulty}</div>
              <h3>{problem.title}</h3>
              <div className="muted small">{problem.license} · {problem.attribution}</div>
              <Button variant="ghost" onClick={() => start(problem.id)} disabled={busy}>Start</Button>
            </Card>
          ))}
        </div>
      </div>
    );
  }

  if (session.loading && !session.data) return <Spinner label="Loading session" />;
  if (session.error) return <ErrorBox message={session.error} />;
  if (!session.data) return null;
  const data = session.data;
  const title = data.problem?.title || data.variant?.surface || data.session.pattern_id;
  const statement = data.problem?.statement || data.variant?.statement || "";
  const done = finish || data.session.status === "done";

  return (
    <div className="stack practice">
      <div className="practice-head">
        <div>
          <div className="eyebrow">{data.session.pattern_id} · {data.session.language} · attempt {data.session.id.slice(-6)}</div>
          <h1>{title}</h1>
          <div className="row-meta">
            <Timer startedAt={data.session.started_at} />
            <Pill tone={data.session.solution_revealed ? "bad" : "info"}>{data.session.hints_used} hint(s)</Pill>
            {pasted && <Pill tone="warn">pasted code</Pill>}
            {data.variant && <Pill tone="warn">transfer variant</Pill>}
          </div>
        </div>
        <div className="row-actions">
          <Button variant="ghost" onClick={() => { localStorage.removeItem("pattern-session"); setSessionId(null); navigate("/practice"); }}>New session</Button>
          <Button onClick={runTests} disabled={busy}><Icon name="play" size={14} /> Run tests</Button>
        </div>
      </div>

      {done ? (
        <FinishPanel finish={finish} data={data} onReview={() => navigate("/review")} onNext={() => { setFinish(null); setSessionId(null); navigate("/practice"); }} />
      ) : (
        <div className="practice-grid">
          <Card className="statement-pane">
            <SectionHead eyebrow="problem" title={title} />
            <Prose text={statement} />
            {data.problem?.examples?.length ? (
              <div className="examples">
                {data.problem.examples.map((example, index) => (
                  <div key={index} className="example">
                    <div><span className="muted">input</span><pre>{example.input}</pre></div>
                    <div><span className="muted">output</span><pre>{example.output}</pre></div>
                    {example.why && <div className="muted small">{example.why}</div>}
                  </div>
                ))}
              </div>
            ) : null}
            {data.problem?.constraints?.length ? (
              <div>
                <div className="eyebrow">constraints</div>
                <ul className="constraints">{data.problem.constraints.map((constraint) => <li key={constraint}>{constraint}</li>)}</ul>
              </div>
            ) : null}
            <div className="muted small">{data.problem?.attribution} · license: {data.problem?.license}</div>
          </Card>

          <div className="practice-right">
            <CodeEditor
              value={code}
              onChange={(value) => setCode(value)}
              language={data.session.language}
              onSubmit={runTests}
              onPaste={() => setPasted(true)}
              placeholder="Write your solution here. Ctrl+Enter runs tests."
            />
            <div className="dock">
              <div className="tabs" role="tablist">
                <button role="tab" aria-selected={tab === "tests"} className={tab === "tests" ? "tab active" : "tab"} onClick={() => setTab("tests")}>Tests {report ? <Pill tone={report.ok ? "good" : "bad"}>{report.passed}/{report.total}</Pill> : null}</button>
                <button role="tab" aria-selected={tab === "hints"} className={tab === "hints" ? "tab active" : "tab"} onClick={() => setTab("hints")}>Hints <Pill>{data.hints.length}</Pill></button>
                <button role="tab" aria-selected={tab === "explanation"} className={tab === "explanation" ? "tab active" : "tab"} onClick={() => setTab("explanation")}>Explain</button>
              </div>
              <div className="dock-body">
                {tab === "tests" && (
                  <div className="stack-sm">
                    <div className="muted small">{data.tests.kind === "function" ? `Entry point: ${data.tests.entry}` : "stdin / stdout"} · {data.tests.cases.length} cases</div>
                    <TestResults report={report} />
                    <label>Custom cases (JSON array)
                      <textarea rows={3} value={customCases} onChange={(event) => setCustomCases(event.target.value)} placeholder='[{"name":"my case","args":[[1,2],3],"expected":[0,1]}]' />
                    </label>
                    {pasted && <div className="notice small"><Icon name="alert" size={14} /> Pasted code cannot earn independent-solution evidence.</div>}
                  </div>
                )}
                {tab === "hints" && (
                  <HintLadder state={data.hint_state} hints={data.hints} onRequest={requestHint} onReveal={reveal} busy={busy} />
                )}
                {tab === "explanation" && (
                  <div className="stack-sm">
                    <label>Explain your approach in your own words
                      <textarea rows={5} value={explanation} onChange={(event) => setExplanation(event.target.value)} placeholder="Invariant, complexity, edge cases, one alternative you rejected." />
                    </label>
                    <label>Counterfactual: what happens if the window shrinks / the input is empty?
                      <input value={counterfactual} onChange={(event) => setCounterfactual(event.target.value)} placeholder="If the array is empty, ..." />
                    </label>
                    <div className="row-actions">
                      <Button variant="ghost" onClick={scoreExplanation} disabled={busy || explanation.trim().length < 20}>Score explanation</Button>
                    </div>
                    {rubric && (
                      <div className="rubric">
                        <div className="rubric-head"><strong>{rubric.score}/{rubric.max}</strong><Pill tone={rubric.score >= 3 ? "good" : "warn"}>{rubric.score >= 3 ? "can count as evidence" : "needs work"}</Pill></div>
                        <div className="rubric-checks">
                          {Object.entries(rubric.checks || {}).map(([key, passed]) => (
                            <span key={key} className={passed ? "gate on" : "gate"}><Icon name={passed ? "check" : "x"} size={12} />{key.replace(/_/g, " ")}</span>
                          ))}
                        </div>
                        {rubric.feedback?.length ? <ul className="reasons">{rubric.feedback.map((item: string) => <li key={item}>{item}</li>)}</ul> : null}
                      </div>
                    )}
                    <label>Complexity (for the evidence record)
                      <input value={complexity} onChange={(event) => setComplexity(event.target.value)} placeholder="O(n) time, O(1) space" />
                    </label>
                    <Button onClick={finishSession} disabled={busy}>Finish session and record evidence</Button>
                    <p className="muted small">Finishing creates evidence, updates mastery and schedules a review. A failed variant marks the pattern for review.</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function FinishPanel({ finish, data, onReview, onNext }: { finish: FinishResult | null; data: SessionView; onReview: () => void; onNext: () => void }) {
  const mastery = finish?.mastery;
  return (
    <Card className="finish-panel">
      <SectionHead eyebrow="session summary" title="Evidence recorded" aside={mastery ? <MasteryBadge level={mastery.level} score={mastery.score} /> : undefined} />
      <div className="metrics-row">
        <div className="metric"><div className="metric-value">{data.session.tests_passed}/{data.session.tests_total}</div><div className="metric-label">tests</div></div>
        <div className="metric"><div className="metric-value">{data.session.hints_used}</div><div className="metric-label">hints</div></div>
        <div className="metric"><div className="metric-value">{finish?.evidence?.length ?? 0}</div><div className="metric-label">evidence items</div></div>
        <div className="metric"><div className="metric-value">{finish?.review?.interval_days ?? "—"}d</div><div className="metric-label">next review</div></div>
      </div>
      {mastery?.gates && (
        <div className="mastery-gates">
          {Object.entries(mastery.gates).map(([key, passed]) => (
            <span key={key} className={passed ? "gate on" : "gate"}><Icon name={passed ? "check" : "lock"} size={12} />{key.replace(/_/g, " ")}</span>
          ))}
        </div>
      )}
      {mastery?.reasons?.length ? <ul className="reasons">{mastery.reasons.map((reason: string) => <li key={reason}>{reason}</li>)}</ul> : null}
      <div className="row-actions">
        <Button onClick={onReview}><Icon name="repeat" size={14} /> Open review</Button>
        <Button variant="ghost" onClick={onNext}>Next problem</Button>
      </div>
    </Card>
  );
}
