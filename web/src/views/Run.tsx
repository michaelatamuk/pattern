import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, ErrorBox, Icon, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import type { AgentDetail } from "../types";

export function RunView({ id, notify }: { id: string; notify: (message: string) => void }) {
  const run = useApi<AgentDetail>(id ? `/api/agent/runs/${id}` : null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!run.data) return;
    const status = run.data.run.status;
    if (status !== "running" && status !== "queued" && status !== "waiting") return;
    const timer = window.setInterval(() => run.reload(), 2500);
    return () => window.clearInterval(timer);
  }, [run.data?.run.status]);

  const resume = async (interruptId: string, response: any) => {
    setBusy(true);
    try {
      await api.post(`/api/agent/runs/${id}/resume`, { interrupt_id: interruptId, response });
      setAnswer("");
      run.reload();
      notify("Run resumed.");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (run.loading && !run.data) return <Spinner label="Loading run" />;
  if (run.error) return <ErrorBox message={run.error} />;
  if (!run.data) return null;
  const { run: row, messages, tool_calls, interrupts } = run.data;
  const pending = interrupts.find((item) => item.status === "pending");

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">agent run · {row.kind}</div>
          <h1>{row.goal}</h1>
          <p className="lede">{row.model || "model"} · {row.provider || "provider"} · {row.tokens || 0} tokens</p>
        </div>
        <Pill tone={row.status === "succeeded" ? "good" : row.status === "failed" ? "bad" : "warn"}>{row.status}</Pill>
      </div>
      {row.error && <ErrorBox message={row.error} />}

      {pending && (
        <Card className="interrupt-card">
          <SectionHead eyebrow={`${pending.kind} interrupt`} title={pending.kind === "question" ? pending.payload.question : pending.payload.title || "Approval required"} />
          {pending.kind === "question" ? (
            <div className="stack-sm">
              {pending.payload.options?.length ? (
                <div className="row-actions">
                  {pending.payload.options.map((option: string) => (
                    <Button key={option} variant="ghost" onClick={() => resume(pending.id, { answer: option })}>{option}</Button>
                  ))}
                </div>
              ) : null}
              <textarea rows={3} value={answer} onChange={(event) => setAnswer(event.target.value)} placeholder="Your answer" />
              <Button onClick={() => resume(pending.id, { answer })} disabled={busy || !answer.trim()}>Send answer</Button>
            </div>
          ) : (
            <div className="stack-sm">
              <div className="hash-line"><Icon name="shield" size={13} /> <code>{pending.payload.payload_hash}</code></div>
              <pre className="payload">{JSON.stringify(pending.payload.payload, null, 2)}</pre>
              <div className="row-actions">
                <Button onClick={() => resume(pending.id, { approved: true })} disabled={busy}>Approve</Button>
                <Button variant="danger" onClick={() => resume(pending.id, { approved: false })} disabled={busy}>Reject</Button>
                <Button variant="quiet" onClick={() => navigate("/report")}>Open approvals</Button>
              </div>
              <p className="muted small">Approving resumes the agent. Execution is a separate human step on the Report page.</p>
            </div>
          )}
        </Card>
      )}

      <div className="two-col">
        <Card>
          <SectionHead eyebrow="conversation" title="Messages" />
          <div className="run-messages">
            {messages.length === 0 && <p className="muted">No messages yet.</p>}
            {messages.map((message) => (
              <div key={message.id} className={`run-message ${message.role}`}>
                <div className="bubble-role">{message.role}</div>
                <div>{message.content}</div>
              </div>
            ))}
          </div>
        </Card>
        <Card>
          <SectionHead eyebrow="trace" title="Tool calls" />
          {tool_calls.length === 0 ? <p className="muted">No tool calls yet.</p> : (
            <div className="stack-sm">
              {tool_calls.map((call) => (
                <details key={call.id} className="tool-call">
                  <summary>
                    <Icon name={call.status === "ok" ? "check" : call.status === "error" ? "x" : "clock"} size={13} />
                    <strong>{call.name}</strong>
                    <Pill tone={call.status === "ok" ? "good" : call.status === "error" ? "bad" : "warn"}>{call.status}</Pill>
                  </summary>
                  <div className="tool-detail">
                    <div className="eyebrow">arguments</div>
                    <pre>{JSON.stringify(call.arguments, null, 2)}</pre>
                    <div className="eyebrow">result</div>
                    <pre>{JSON.stringify(call.result, null, 2).slice(0, 4000)}</pre>
                    {call.citations?.length ? <div className="muted small">{call.citations.length} citation(s)</div> : null}
                  </div>
                </details>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
