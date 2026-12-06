import { useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, Empty, Icon, Spinner, ErrorBox } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import { DojoView } from "./Dojo";

export function PracticeView({ id, notify }: { id?: string; notify: (message: string) => void }) {
  const [stored] = useState<string | null>(() =>
    typeof localStorage !== "undefined" ? localStorage.getItem("pattern-session") : null,
  );
  const [sessionId, setSessionId] = useState<string | null>(id || null);
  const [checking, setChecking] = useState(!id && Boolean(stored));
  const [busy, setBusy] = useState(false);
  const [topic, setTopic] = useState<string>("");
  const [manual, setManual] = useState(false);
  const brief = useApi<any>("/api/brief/today");
  const problems = useApi<{ problems: any[] }>(sessionId ? null : "/api/problems");

  const topics = useMemo(() => {
    const counts = new Map<string, number>();
    for (const problem of problems.data?.problems || []) {
      counts.set(problem.primary_pattern, (counts.get(problem.primary_pattern) || 0) + 1);
    }
    return [...counts.entries()];
  }, [problems.data]);

  // A stored session can be stale after local data changes. Verify it quietly and
  // fall back to the picker instead of showing a missing-session error.
  useEffect(() => {
    if (id || !stored) return;
    let cancelled = false;
    api.get(`/api/sessions/${stored}`)
      .then(() => { if (!cancelled) setSessionId(stored); })
      .catch(() => {
        if (!cancelled) {
          localStorage.removeItem("pattern-session");
          setSessionId(null);
        }
      })
      .finally(() => { if (!cancelled) setChecking(false); });
    return () => { cancelled = true; };
  }, [id, stored]);

  useEffect(() => {
    if (sessionId) localStorage.setItem("pattern-session", sessionId);
  }, [sessionId]);

  const planTopic = useMemo(() => {
    const ids = (brief.data?.plan?.items || []).map((item: any) => item.pattern_id);
    return ids.find((name: string) => topics.some(([topicName]) => topicName === name)) || "";
  }, [brief.data, topics]);

  useEffect(() => {
    if (manual) return;
    if (planTopic && topic !== planTopic) {
      setTopic(planTopic);
      return;
    }
    if (!topic && !brief.loading) {
      const fallback = topics[0]?.[0];
      if (fallback) setTopic(fallback);
    }
  }, [planTopic, topics, topic, brief.loading, manual]);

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
        onRestart={(nextId) => {
          setSessionId(nextId);
          navigate(`/practice/${nextId}`);
        }}
        onExit={() => {
          localStorage.removeItem("pattern-session");
          setSessionId(null);
          navigate("/practice");
        }}
      />
    );
  }

  if (checking) return <Spinner label="Opening practice" />;

  if (brief.data && !brief.data.profile) {
    return (
      <Card>
        <Empty
          title="Set your goal first"
          action={<Button onClick={() => navigate("/plan")}><Icon name="arrow" size={14} /> Set your goal</Button>}
        >
          Practice follows a plan. Tell Pattern the role, the timeline and the hours, then it
          picks the first topic for you.
        </Empty>
      </Card>
    );
  }

  const visible = (problems.data?.problems || []).filter((problem) => problem.primary_pattern === topic);

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">practice</div>
          <h1>Practice</h1>
          <p className="lede">Pick a problem to start. The recommended one follows this week's plan.</p>
        </div>
      </div>

      {topics.length > 0 && (
        <>
          <div className="filter-row">
            {topics.map(([name]) => (
              <button
                key={name}
                className={`chip ${topic === name ? "active" : ""}`}
                onClick={() => { setTopic(name); setManual(true); }}
              >
                {name.replace(/-/g, " ")}
              </button>
            ))}
          </div>
          <p className="muted small">
            {!topic
              ? "Choosing a topic…"
              : topic === planTopic
                ? "Selected from this week's plan."
                : `Showing ${topic.replace(/-/g, " ")}.`}
          </p>
        </>
      )}

      {problems.loading && <Spinner label="Loading problems" />}
      {problems.error && <ErrorBox message={problems.error} />}
      <div className="problem-grid">
        {visible.map((problem, index) => (
          <button key={problem.id} className="pattern-tile" onClick={() => start(problem.id)} disabled={busy}>
            <div className="pattern-tile-head">
              <div>
                <div className="eyebrow">{problem.difficulty}</div>
                <h3>{problem.title}</h3>
              </div>
              <Icon name="arrow" size={16} />
            </div>
            <div className="row-meta">
              <span className="muted small">
                {problem.license === "original" ? "Original problem" : problem.attribution}
              </span>
              {index === 0 && topic === planTopic && <span className="pill good">Recommended</span>}
            </div>
          </button>
        ))}
      </div>
      {problems.data?.problems?.length === 0 && (
        <Card><p className="muted">No problems yet.</p></Card>
      )}
      <p className="muted small">
        Hints come one step at a time. Run the tests whenever you like. After they pass, explain
        your solution in your own words — that is what counts.
      </p>
    </div>
  );
}
