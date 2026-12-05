import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, ErrorBox, Icon, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";

const RUBRIC = ["clarified the problem", "stated an invariant", "analysed complexity", "handled edge cases", "communicated trade-offs"];

export function MockView({ id, notify }: { id?: string; notify: (message: string) => void }) {
  const mock = useApi<any>(id ? `/api/mock/${id}` : null);
  const [company, setCompany] = useState("");
  const [role, setRole] = useState("backend");
  const [pattern, setPattern] = useState("two-pointers");
  const [answer, setAnswer] = useState("");
  const [rubric, setRubric] = useState<Record<string, number>>(Object.fromEntries(RUBRIC.map((key) => [key, 3])));
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (mock.data) {
      const transcript = mock.data.transcript || [];
      if (transcript.length) window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
    }
  }, [mock.data]);

  const start = async () => {
    setBusy(true);
    try {
      const data = await api.post<any>("/api/mock", { company, role, pattern_id: pattern });
      navigate(`/mock/${data.id}`);
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const send = async () => {
    if (!id) return;
    setBusy(true);
    try {
      await api.post(`/api/mock/${id}/answer`, { answer });
      setAnswer("");
      mock.reload();
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const finish = async () => {
    if (!id) return;
    setBusy(true);
    try {
      const data = await api.post<any>(`/api/mock/${id}/finish`, { rubric, pattern_id: pattern });
      setResult(data);
      mock.reload();
      notify("Mock finished. Formative feedback recorded.");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (!id) {
    return (
      <div className="stack">
        <div className="hero">
          <div>
            <div className="eyebrow">mock interview</div>
            <h1>Rehearse the conversation, not just the code</h1>
            <p className="lede">A text interview with clarifying questions, complexity follow-ups and a rubric. Formative feedback, not a hiring decision.</p>
          </div>
        </div>
        <Card className="narrow">
          <SectionHead eyebrow="setup" title="New mock" />
          <div className="form-grid">
            <label>Company (optional)<input value={company} onChange={(event) => setCompany(event.target.value)} placeholder="Fictional Corp" /></label>
            <label>Role<input value={role} onChange={(event) => setRole(event.target.value)} placeholder="backend" /></label>
            <label>Pattern<select value={pattern} onChange={(event) => setPattern(event.target.value)}><option value="two-pointers">two pointers</option><option value="arrays">arrays</option></select></label>
          </div>
          <Button onClick={start} disabled={busy}><Icon name="mic" size={14} /> Start mock</Button>
        </Card>
      </div>
    );
  }

  if (mock.loading && !mock.data) return <Spinner label="Loading mock" />;
  if (mock.error) return <ErrorBox message={mock.error} />;
  if (!mock.data) return null;
  const transcript = mock.data.transcript || [];

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">mock · {mock.data.company || "practice"}</div>
          <h1>{mock.data.role || "Interview"} mock</h1>
          <p className="lede">Answer one question at a time. Explain before you code.</p>
        </div>
        <Pill tone={mock.data.status === "done" ? "good" : "warn"}>{mock.data.status}</Pill>
      </div>
      <div className="two-col">
        <Card className="chat">
          <div className="chat-log">
            {transcript.map((message: any, index: number) => (
              <div key={index} className={`bubble ${message.role}`}>
                <div className="bubble-role">{message.role}</div>
                <div>{message.content}</div>
              </div>
            ))}
          </div>
          {mock.data.status !== "done" && (
            <div className="chat-input">
              <textarea rows={3} value={answer} onChange={(event) => setAnswer(event.target.value)} placeholder="Your answer. Think aloud: clarify, approach, complexity, edge cases." />
              <Button onClick={send} disabled={busy || !answer.trim()}><Icon name="send" size={14} /> Send</Button>
            </div>
          )}
        </Card>
        <Card>
          <SectionHead eyebrow="rubric" title="Score yourself honestly" />
          {RUBRIC.map((dimension) => (
            <label key={dimension} className="range-row">
              <span>{dimension}</span>
              <input type="range" min={0} max={5} value={rubric[dimension]} onChange={(event) => setRubric({ ...rubric, [dimension]: Number(event.target.value) })} />
              <strong>{rubric[dimension]}</strong>
            </label>
          ))}
          <Button onClick={finish} disabled={busy || mock.data.status === "done"}>Finish and record feedback</Button>
          {result && (
            <div className="stack-sm">
              <div className="muted small">{result.feedback}</div>
              <Pill tone="info">evidence recorded · {result.mastery?.level}</Pill>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
