import { api } from "../api";
import { Button, Card, ErrorBox, Icon, MasteryBadge, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import type { Brief, MasteryCard } from "../types";

export function TodayView({ notify }: { notify: (message: string) => void }) {
  const { data, error, loading, reload } = useApi<Brief>("/api/brief/today");
  const patterns = useApi<{ patterns: MasteryCard[] }>("/api/patterns");

  if (loading && !data) return <Spinner label="Reading your plan" />;
  if (error) return <ErrorBox message={error} />;
  if (!data) return null;

  if (!data.profile) {
    return (
      <div className="stack">
        <div className="hero">
          <div>
            <div className="eyebrow">first run</div>
            <h1>Set a goal, get a loop</h1>
            <p className="lede">
              Tell Pattern the role, the timeline and the hours. It builds a plan by pattern,
              then gives you one small thing to do today.
            </p>
          </div>
          <Button onClick={() => navigate("/plan")}><Icon name="arrow" size={14} /> Set your goal</Button>
        </div>
        <Card className="onboarding">
          <div className="onboarding-steps">
            <div><strong>1</strong><span>Pick a role and a deadline.</span></div>
            <div><strong>2</strong><span>Start with two pointers.</span></div>
            <div><strong>3</strong><span>Answer one question at a time.</span></div>
            <div><strong>4</strong><span>Prove it with code, then in your own words.</span></div>
          </div>
          <p className="muted small">No account, no cloud, no model key required.</p>
        </Card>
      </div>
    );
  }

  const mission = data.mission;
  const patternId = mission?.plan?.[0]?.pattern_id || "";
  const card = (patterns.data?.patterns || []).find((item) => item.pattern.id === patternId);

  const advance = async (stepId: string) => {
    if (!mission) return;
    try {
      await api.post(`/api/missions/${mission.id}/steps/${stepId}/advance`);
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
          <h1>{mission?.title || "Set a goal, get a loop"}</h1>
          <p className="lede">{mission?.goal || "Pick a target role and timeline; Pattern will build the plan."}</p>
        </div>
        <div className="hero-actions">
          <Button onClick={() => navigate("/practice")}><Icon name="play" size={14} /> Start the loop</Button>
          {data.due_reviews.length > 0 && (
            <Button variant="ghost" onClick={() => navigate("/review")}>
              <Icon name="repeat" size={14} /> {data.due_reviews.length} review(s) due
            </Button>
          )}
        </div>
      </div>

      {data.catch_up?.needed && (
        <Card className="catchup">
          <Icon name="refresh" size={18} />
          <div>
            <strong>{data.catch_up.message}</strong>
            <p className="muted small">No streak to lose. The mission is rebuilt from your evidence.</p>
          </div>
          <Button variant="ghost" onClick={() => navigate("/plan")}>Re-plan</Button>
        </Card>
      )}

      <div className="today-grid">
        <Card>
          <SectionHead
            eyebrow="mission"
            title="Today's loop"
            aside={<Pill tone="info">{mission?.status}</Pill>}
          />
          <ol className="steps">
            {mission?.steps?.map((step) => (
              <li key={step.id} className={step.status}>
                <span className="step-mark">
                  <Icon name={step.status === "done" ? "check" : "arrow"} size={13} />
                </span>
                <div>
                  <strong>{step.title}</strong>
                  <div className="muted small">{step.owner} · {step.status}</div>
                </div>
                {step.status !== "done" && (
                  <button className="icon-btn" onClick={() => advance(step.id)} aria-label="Mark step done">
                    <Icon name="check" size={14} />
                  </button>
                )}
              </li>
            ))}
          </ol>
        </Card>

        <Card className="proof-panel">
          <SectionHead
            eyebrow="proof"
            title={card ? card.pattern.name : "No evidence yet"}
            aside={card ? <MasteryBadge level={card.level} score={card.score} /> : undefined}
          />
          {card ? (
            <>
              <div className="proof-gates">
                {Object.entries(card.gates).map(([key, passed]) => (
                  <div key={key} className={passed ? "proof-gate on" : "proof-gate"}>
                    <Icon name={passed ? "check" : "lock"} size={13} />
                    <span>{key.replace(/_/g, " ")}</span>
                  </div>
                ))}
              </div>
              <div className="muted small">
                {card.evidence_count} evidence item(s)
                {card.next_review_at ? ` · next review ${new Date(card.next_review_at).toLocaleDateString()}` : ""}
              </div>
              <Button variant="quiet" onClick={() => navigate(`/patterns/${card.pattern.id}`)}>
                Open the evidence
              </Button>
            </>
          ) : (
            <p className="muted small">Solve one problem and the four gates appear here.</p>
          )}
          <div className="proof-foot">
            <span className="muted small">Readiness</span>
            <strong>{data.readiness.score}/100</strong>
            <span className="muted small">{data.readiness.label}</span>
          </div>
        </Card>
      </div>

      {data.plan && (
        <Card>
          <SectionHead
            eyebrow="this week"
            title={`Week ${currentWeek(data.plan)}`}
            aside={<Pill>{data.plan.weeks} weeks</Pill>}
          />
          <div className="week-line">
            {data.plan.items
              .filter((item: any) => item.week === currentWeek(data.plan))
              .map((item: any) => (
                <span key={item.id} className="week-item">
                  <strong>{item.pattern_id}</strong>
                  <span className="muted small">{item.target_minutes} min</span>
                </span>
              ))}
          </div>
        </Card>
      )}

      {!data.model_configured && (
        <p className="muted small">
          Offline coach. The dojo, judge, reviews and mastery work without a model.{" "}
          <a href="#/settings">Connect one</a> for hint phrasing and mock feedback.
        </p>
      )}
    </div>
  );
}

function currentWeek(plan: any): number {
  const created = plan?.created_at ? new Date(plan.created_at).getTime() : Date.now();
  const weeks = Math.floor((Date.now() - created) / (7 * 24 * 3600 * 1000));
  return Math.min(plan?.weeks || 1, Math.max(1, weeks + 1));
}
