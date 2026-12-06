import { api } from "../api";
import { Button, Card, ErrorBox, Icon, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import type { Brief, MasteryCard } from "../types";

const GATE_LABELS: Record<string, string> = {
  independent_solution: "Solved without hints",
  variant_transfer: "Solved a new problem with the same idea",
  verified_explanation: "Explained it yourself",
  recent_recall: "Remembered it later",
};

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
            <h1>Set a goal, get a plan</h1>
            <p className="lede">
              Tell Pattern the role, the timeline and the hours. It picks a topic and gives you
              one small thing to do today.
            </p>
          </div>
          <Button onClick={() => navigate("/plan")}><Icon name="arrow" size={14} /> Set your goal</Button>
        </div>
        <Card className="onboarding">
          <div className="onboarding-steps">
            <div><strong>1</strong><span>Pick a role and a deadline.</span></div>
            <div><strong>2</strong><span>Start with two pointers.</span></div>
            <div><strong>3</strong><span>Answer one question at a time.</span></div>
            <div><strong>4</strong><span>Prove it with code and your own words.</span></div>
          </div>
          <p className="muted small">No account, no cloud, no model key required.</p>
        </Card>
      </div>
    );
  }

  const mission = data.mission;
  const patternId = mission?.plan?.[0]?.pattern_id || "";
  const card = (patterns.data?.patterns || []).find((item) => item.pattern.id === patternId);
  const patternName = card?.pattern.name || "practice";
  const gates = card?.gates || {};
  const done = Object.values(gates).filter(Boolean).length;
  const started = (card?.evidence_count || 0) > 0;

  const advance = async (stepId: string) => {
    if (!mission) return;
    try {
      await api.post(`/api/missions/${mission.id}/steps/${stepId}/advance`);
      reload();
    } catch (reason) {
      notify(String(reason));
    }
  };

  const weekItems = (data.plan?.items || []).filter(
    (item: any) => item.week === currentWeek(data.plan),
  );
  const weekHours = Math.round(
    weekItems.reduce((sum: number, item: any) => sum + item.target_minutes, 0) / 60,
  );
  const dateLabel = new Date(`${data.date}T00:00:00`).toLocaleDateString(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
  });
  const stepDone = [0, 1, 2].map((index) => mission?.steps?.[index]?.status === "done");
  const stepTitles = [
    `Solve one ${patternName} problem`,
    "Explain your approach in your own words",
    "Save the result and schedule a review",
  ];

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">{dateLabel}</div>
          <h1>Today: {patternName}</h1>
          <p className="lede">
            {started
              ? "Keep it fresh: one problem, then explain your approach."
              : `You haven't started this topic yet. Solve one ${patternName} problem, then explain your approach in your own words.`}
          </p>
        </div>
        <div className="hero-actions">
          <Button onClick={() => navigate("/practice")}>
            <Icon name="play" size={14} /> {stepDone.every(Boolean) ? "Practice again" : "Start today's practice"}
          </Button>
          {data.due_reviews.length > 0 && (
            <Button variant="ghost" onClick={() => navigate("/review")}>
              <Icon name="repeat" size={14} />
              {data.due_reviews.length === 1
                ? "1 review due"
                : `${data.due_reviews.length} reviews due`}
            </Button>
          )}
        </div>
      </div>

      {data.catch_up?.needed && (
        <Card className="catchup">
          <Icon name="refresh" size={18} />
          <div>
            <strong>{data.catch_up.message}</strong>
            <p className="muted small">Nothing is lost. Today is rebuilt from your evidence.</p>
          </div>
          <Button variant="ghost" onClick={() => navigate("/plan")}>Re-plan</Button>
        </Card>
      )}

      <div className="today-grid">
        <Card>
          <SectionHead eyebrow="today's plan" title="Three small steps" />
          <ol className="steps">
            {stepTitles.map((title, index) => {
              const step = mission?.steps?.[index];
              const doneHere = stepDone[index] || step?.status === "done";
              return (
                <li key={index} className={doneHere ? "done" : ""}>
                  <span className="step-mark">
                    <Icon name={doneHere ? "check" : "arrow"} size={13} />
                  </span>
                  <div>
                    <strong>{title}</strong>
                    <div className="muted small">{doneHere ? "Done" : "Not yet"}</div>
                  </div>
                  {step && !doneHere && (
                    <button className="icon-btn" onClick={() => advance(step.id)} aria-label="Mark this step done" title="Mark done">
                      <Icon name="check" size={14} />
                    </button>
                  )}
                </li>
              );
            })}
          </ol>
        </Card>

        <Card className="proof-panel">
          <SectionHead eyebrow="progress" title="Your progress so far" aside={<Pill>{done} of 4</Pill>} />
          <div className="muted small">{patternName}</div>
          <div className="proof-gates">
            {Object.entries(gates).map(([key, passed]) => (
              <div key={key} className={passed ? "proof-gate on" : "proof-gate"}>
                <Icon name={passed ? "check" : "lock"} size={13} />
                <span>{GATE_LABELS[key] || key}</span>
              </div>
            ))}
          </div>
          <div className="muted small">
            {card?.next_review_at
              ? `Next review: ${new Date(card.next_review_at).toLocaleDateString()}`
              : "A review is scheduled after you finish a session."}
          </div>
          <Button variant="quiet" onClick={() => navigate(`/patterns/${patternId}`)}>
            See the details
          </Button>
        </Card>
      </div>

      {data.plan && (
        <Card>
          <SectionHead
            eyebrow="this week"
            title={weekHours > 0 ? `About ${weekHours} hours` : "This week"}
            aside={<Pill>{data.plan.weeks}-week plan</Pill>}
          />
          <div className="week-line">
            {weekItems.map((item: any) => (
              <span key={item.id} className="week-item">
                <strong>{String(item.pattern_id).replace(/-/g, " ")}</strong>
              </span>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

function currentWeek(plan: any): number {
  const created = plan?.created_at ? new Date(plan.created_at).getTime() : Date.now();
  const weeks = Math.floor((Date.now() - created) / (7 * 24 * 3600 * 1000));
  return Math.min(plan?.weeks || 1, Math.max(1, weeks + 1));
}
