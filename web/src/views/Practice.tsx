import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, Icon, Pill, Spinner, ErrorBox } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import { DojoView } from "./Dojo";

export function PracticeView({ id, notify }: { id?: string; notify: (message: string) => void }) {
  const stored = typeof localStorage !== "undefined" ? localStorage.getItem("pattern-session") : null;
  const [sessionId, setSessionId] = useState<string | null>(id || stored);
  const [busy, setBusy] = useState(false);
  const problems = useApi<{ problems: any[] }>(sessionId ? null : "/api/problems?pattern_id=two-pointers");

  useEffect(() => {
    if (sessionId) localStorage.setItem("pattern-session", sessionId);
  }, [sessionId]);

  const start = async (problemId = "") => {
    setBusy(true);
    try {
      const data = await api.post<any>("/api/sessions", { problem_id: problemId });
      setSessionId(data.session.id);
      navigate(`/practice/${data.session.id}`);
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (sessionId) {
    return (
      <DojoView
        sessionId={sessionId}
        notify={notify}
        onExit={() => {
          localStorage.removeItem("pattern-session");
          setSessionId(null);
          navigate("/practice");
        }}
      />
    );
  }

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">practice</div>
          <h1>One idea at a time</h1>
          <p className="lede">Pattern asks a few short questions, then you write the loop. No wall of text.</p>
        </div>
        <Button onClick={() => start()} disabled={busy}><Icon name="play" size={14} /> Start today's</Button>
      </div>

      {problems.loading && <Spinner label="Choosing" />}
      {problems.error && <ErrorBox message={problems.error} />}
      <div className="problem-grid">
        {problems.data?.problems?.map((problem) => (
          <button key={problem.id} className="pattern-tile" onClick={() => start(problem.id)} disabled={busy}>
            <div className="pattern-tile-head">
              <div>
                <div className="eyebrow">{problem.difficulty}</div>
                <h3>{problem.title}</h3>
              </div>
              <Icon name="arrow" size={16} />
            </div>
            <div className="muted small">{problem.license} · {problem.attribution}</div>
          </button>
        ))}
      </div>
      {problems.data?.problems?.length === 0 && (
        <Card><p className="muted">No problems for this pattern yet.</p></Card>
      )}
      <p className="muted small">Hints are level-locked. Tests are deterministic. Your explanation is what turns a solved problem into evidence.</p>
      <Pill tone="info">two pointers</Pill>
    </div>
  );
}
