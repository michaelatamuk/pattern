import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, CodeEditor, Empty, ErrorBox, Icon, Pill, Spinner, TestResults } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import { DrillCard } from "./Drill";
import type { TestReport } from "../types";

export function ReviewView({ notify }: { notify: (message: string) => void }) {
  const reviews = useApi<{ due: any[]; all: any[] }>("/api/reviews");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const due = reviews.data?.due || [];
  const selected = due.find((item) => item.id === selectedId) || due[0];

  useEffect(() => {
    if (!selectedId && due[0]) setSelectedId(due[0].id);
  }, [due, selectedId]);

  useEffect(() => {
    setCode("");
    setResult(null);
  }, [selected?.id]);

  const complete = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      const data = await api.post<any>(`/api/reviews/${selected.id}/complete`, { code });
      setResult(data);
      reviews.reload();
      notify(data.tests.ok ? "Recall passed. Interval expanded." : "Recall lapsed. Interval reset to one day.");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (reviews.loading && !reviews.data) return <Spinner label="Checking what is due" />;
  if (reviews.error) return <ErrorBox message={reviews.error} />;

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">spaced review</div>
          <h1>{due.length === 0 ? "Nothing due" : due.length === 1 ? "1 pattern due" : `${due.length} patterns due`}</h1>
          <p className="lede">
            Recall the invariant from memory, then solve a fresh variant. A pass expands the
            interval; a lapse resets it to one day.
          </p>
        </div>
      </div>

      {!selected ? (
        <Card>
          <Empty
            title="No reviews due"
            action={<Button variant="ghost" onClick={() => navigate("/")}>Back to Today</Button>}
          >
            A review is scheduled after you finish a practice session.
          </Empty>
        </Card>
      ) : null}

      <DrillCard notify={notify} />

      {selected && (
        <div className="review-focus">
          <Card className="dojo-card">
            <div className="review-head">
              <div>
                <div className="dojo-step-label">recall · {selected.pattern_name || selected.pattern_id}</div>
                <h2 className="dojo-prompt">{selected.recall_prompt || "State the invariant, then solve the variant."}</h2>
              </div>
              <div className="review-meta">
                <Pill tone="warn">{selected.interval_days}d interval</Pill>
                <span className="muted small">due {new Date(selected.due_at).toLocaleDateString()}</span>
              </div>
            </div>

            {!result ? (
              <>
                <CodeEditor
                  value={code}
                  onChange={setCode}
                  language="python"
                  onSubmit={complete}
                  placeholder="Write the variant solution from memory. No notes."
                />
                <div className="row-actions">
                  <Button onClick={complete} disabled={busy || !code.trim()}>Submit recall</Button>
                  {due.length > 1 && (
                    <Button variant="quiet" onClick={() => selectNext(due, selected.id, setSelectedId)}>
                      Skip for now
                    </Button>
                  )}
                </div>
              </>
            ) : (
              <div className="stack-sm">
                <TestResults report={result.tests as TestReport} />
                <div className="row-meta">
                  <Pill tone={result.tests.ok ? "good" : "bad"}>
                    {result.tests.ok ? "recalled" : "lapsed"}
                  </Pill>
                  <Pill tone="info">next in {result.next_review?.interval_days}d</Pill>
                  <Pill>{result.mastery?.level}</Pill>
                </div>
                <div className="row-actions">
                  <Button onClick={() => { setResult(null); selectNext(due, selected.id, setSelectedId); }}>
                    Next review
                  </Button>
                </div>
              </div>
            )}
          </Card>

          {due.length > 1 && (
            <div className="review-queue">
              {due.map((review) => (
                <button
                  key={review.id}
                  className={`review-chip ${review.id === selected.id ? "active" : ""}`}
                  onClick={() => setSelectedId(review.id)}
                >
                  <Icon name="repeat" size={13} />
                  <span>{review.pattern_name || review.pattern_id}</span>
                  <span className="muted small">{review.interval_days}d</span>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      <Card>
        <div className="eyebrow">history</div>
        <div className="stack-sm">
          {(reviews.data?.all || []).filter((item) => item.status !== "due").slice(0, 8).map((review) => (
            <div key={review.id} className="plan-row">
              <span>{review.pattern_id}</span>
              <span className="muted small">{new Date(review.completed_at || review.due_at).toLocaleDateString()}</span>
              <Pill tone={review.result?.success ? "good" : "warn"}>{review.status}</Pill>
            </div>
          ))}
          {(reviews.data?.all || []).filter((item) => item.status !== "due").length === 0 && (
            <p className="muted small">No completed reviews yet.</p>
          )}
        </div>
      </Card>
    </div>
  );
}

function selectNext(due: any[], currentId: string, setSelectedId: (id: string) => void) {
  const index = due.findIndex((item) => item.id === currentId);
  const next = due[(index + 1) % due.length];
  if (next) setSelectedId(next.id);
}
