import { api } from "../api";
import { Button, Card, Empty, ErrorBox, Icon, MasteryCard, Metric, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import type { Brief } from "../types";

export function TodayView({ notify }: { notify: (message: string) => void }) {
  const { data, error, loading, reload } = useApi<Brief>("/api/brief/today");

  if (loading && !data) return <Spinner label="Reading your plan" />;
  if (error) return <ErrorBox message={error} />;
  if (!data) return null;
  const mission = data.mission;

  const advance = async (stepId: string) => {
    try {
      await api.post(`/api/missions/${mission.id}/steps/${stepId}/advance`);
      notify("Step done.");
      reload();
    } catch (reason) {
      notify(String(reason));
    }
  };

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">today · {data.date}</div>
          <h1>{mission?.title || "Start with a goal"}</h1>
          <p className="lede">{mission?.goal || "Set a target role and timeline, then Pattern builds a plan by pattern."}</p>
        </div>
        <div className="hero-actions">
          {data.due_reviews.length > 0 ? (
            <Button onClick={() => navigate("/review")}><Icon name="repeat" size={15} /> Review {data.due_reviews.length} due</Button>
          ) : (
            <Button onClick={() => navigate("/practice")}><Icon name="code" size={15} /> Practice now</Button>
          )}
          {!data.plan && <Button variant="ghost" onClick={() => navigate("/plan")}>Set your goal</Button>}
        </div>
      </div>

      {data.catch_up?.needed && (
        <Card className="catchup">
          <Icon name="refresh" size={18} />
          <div>
            <strong>{data.catch_up.message}</strong>
            <p className="muted small">No streak to lose. The plan is rebuilt from your evidence.</p>
          </div>
          <Button variant="ghost" onClick={() => navigate("/plan")}>Re-plan</Button>
        </Card>
      )}

      <div className="metrics-row">
        <Metric label="readiness" value={`${data.readiness.score}/100`} hint={data.readiness.label} />
        <Metric label="due reviews" value={data.due_reviews.length} hint="patterns, not flashcards" />
        <Metric label="patterns with evidence" value={data.metrics.patterns_with_evidence} hint={`${data.metrics.evidence_count} evidence items`} />
        <Metric label="transfer rate" value={`${data.metrics.transfer_rate}%`} hint="variants passed after a solve" />
      </div>

      {!data.model_configured && (
        <Card className="notice">
          <Icon name="alert" size={16} />
          <div><strong>Model not configured.</strong> Deterministic hints, tests, review and mastery still work. Set <code>PATTERN_MODEL_API_KEY</code> for the agent's phrasing, variant generation and mock feedback.</div>
        </Card>
      )}

      <div className="two-col">
        <Card>
          <SectionHead eyebrow="mission" title="Today's loop" aside={<Pill tone="info">{mission?.status}</Pill>} />
          <ol className="steps">
            {mission?.steps?.map((step) => (
              <li key={step.id} className={step.status}>
                <span className="step-mark"><Icon name={step.status === "done" ? "check" : "arrow"} size={13} /></span>
                <div>
                  <strong>{step.title}</strong>
                  <div className="muted small">{step.owner} · {step.status}</div>
                </div>
                {step.status !== "done" && (
                  <button className="icon-btn" onClick={() => advance(step.id)} aria-label="Mark step done"><Icon name="check" size={14} /></button>
                )}
              </li>
            ))}
          </ol>
        </Card>

        <Card>
          <SectionHead eyebrow="focus" title="Weak patterns" aside={<Button variant="quiet" onClick={() => navigate("/patterns")}>All patterns</Button>} />
          {data.weak_patterns.length === 0 ? (
            <Empty title="No evidence yet">Solve one problem and Pattern will show you what is actually weak.</Empty>
          ) : (
            <div className="stack-sm">
              {data.weak_patterns.map((card) => <MasteryCard key={card.pattern.id} card={card} />)}
            </div>
          )}
        </Card>
      </div>

      <Card>
        <SectionHead eyebrow="plan" title="This week" aside={data.plan ? <Pill>{data.plan.weeks} weeks</Pill> : undefined} />
        {data.plan ? (
          <div className="plan-strip">
            {data.plan.items.filter((item: any) => item.week <= 2).map((item: any) => (
              <div key={item.id} className="plan-chip">
                <strong>{item.pattern_id}</strong>
                <span>{item.target_minutes} min · week {item.week}</span>
              </div>
            ))}
          </div>
        ) : (
          <Empty title="No plan yet" action={<Button onClick={() => navigate("/plan")}>Set your goal</Button>}>Pattern plans by pattern and prerequisite, not by problem number.</Empty>
        )}
      </Card>
    </div>
  );
}
