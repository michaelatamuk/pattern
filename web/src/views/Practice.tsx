import { useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, Icon, Spinner, ErrorBox } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import { DojoView } from "./Dojo";

export function PracticeView({ id, notify }: { id?: string; notify: (message: string) => void }) {
  const stored = typeof localStorage !== "undefined" ? localStorage.getItem("pattern-session") : null;
  const [sessionId, setSessionId] = useState<string | null>(id || stored);
  const [busy, setBusy] = useState(false);
  const [topic, setTopic] = useState<string>("");
  const brief = useApi<any>(sessionId ? null : "/api/brief/today");
  const problems = useApi<{ problems: any[] }>(sessionId ? null : "/api/problems");

  const topics = useMemo(() => {
    const counts = new Map<string, number>();
    for (const problem of problems.data?.problems || []) {
      counts.set(problem.primary_pattern, (counts.get(problem.primary_pattern) || 0) + 1);
    }
    return [...counts.entries()];
  }, [problems.data]);

  useEffect(() => {
    if (sessionId) localStorage.setItem("pattern-session", sessionId);
  }, [sessionId]);

  useEffect(() => {
    if (topic || brief.loading) return;
    const planTopics = (brief.data?.plan?.items || []).map((item: any) => item.pattern_id);
    const fromPlan = planTopics.find((name: string) => topics.some(([topicName]) => topicName === name));
    const pick = fromPlan || topics[0]?.[0];
    if (pick) setTopic(pick);
  }, [brief.data, brief.loading, topics, topic]);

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

  const visible = (problems.data?.problems || []).filter((problem) => problem.primary_pattern === topic);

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

      {topics.length > 0 && (
        <div className="filter-row">
          {topics.map(([name, count]) => (
            <button key={name} className={`chip ${topic === name ? "active" : ""}`} onClick={() => setTopic(name)}>
              {name} <span className="muted">{count}</span>
            </button>
          ))}
        </div>
      )}

      {problems.loading && <Spinner label="Choosing" />}
      {problems.error && <ErrorBox message={problems.error} />}
      <div className="problem-grid">
        {visible.map((problem) => (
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
        <Card><p className="muted">No problems yet.</p></Card>
      )}
      <p className="muted small">Hints are level-locked. Tests are deterministic. Your explanation is what turns a solved problem into evidence.</p>
    </div>
  );
}
