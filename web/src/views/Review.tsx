import { useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, CodeEditor, Empty, ErrorBox, Icon, Pill, SectionHead, Spinner, TestResults } from "../components";
import { useApi } from "../hooks";
import type { TestReport } from "../types";

export function ReviewView({ notify }: { notify: (message: string) => void }) {
  const reviews = useApi<{ due: any[]; all: any[] }>("/api/reviews");
  const [selected, setSelected] = useState<any>(null);
  const [code, setCode] = useState("");
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const complete = async (reviewId: string) => {
    setBusy(true);
    try {
      const data = await api.post<any>(`/api/reviews/${reviewId}/complete`, { code });
      setResult(data);
      reviews.reload();
      notify(data.tests.ok ? "Review passed. Interval expanded." : "Review lapsed. Interval reset to 1 day.");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (reviews.loading && !reviews.data) return <Spinner label="Checking what is due" />;
  if (reviews.error) return <ErrorBox message={reviews.error} />;
  const due = reviews.data?.due || [];
  const all = reviews.data?.all || [];

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">spaced review</div>
          <h1>Recall before you re-solve</h1>
          <p className="lede">Reviews are scheduled per pattern at 1, 3, 7 and 21 days. A lapse resets to one day; a pass expands. Interleaved, not ten of the same thing.</p>
        </div>
      </div>

      <div className="two-col">
        <Card>
          <SectionHead eyebrow="due" title={`${due.length} review(s)`} />
          {due.length === 0 ? <Empty title="Nothing due">Finish a session and Pattern schedules the first review.</Empty> : (
            <div className="stack-sm">
              {due.map((review) => (
                <button key={review.id} className={`review-row ${selected?.id === review.id ? "active" : ""}`} onClick={() => { setSelected(review); setResult(null); setCode(""); }}>
                  <div>
                    <strong>{review.pattern_name || review.pattern_id}</strong>
                    <div className="muted small">due {new Date(review.due_at).toLocaleDateString()} · every {review.interval_days}d</div>
                  </div>
                  <Icon name="chevron" size={14} />
                </button>
              ))}
            </div>
          )}
          <SectionHead eyebrow="history" title="Recent reviews" />
          <div className="stack-sm">
            {all.filter((item) => item.status !== "due").slice(0, 8).map((review) => (
              <div key={review.id} className="plan-row">
                <span>{review.pattern_id}</span>
                <Pill tone={review.result?.success ? "good" : "warn"}>{review.status}</Pill>
              </div>
            ))}
            {all.length === 0 && <p className="muted small">No reviews yet.</p>}
          </div>
        </Card>

        <Card>
          {!selected ? <Empty title="Pick a due review">You will get a recall prompt and a fresh variant.</Empty> : (
            <div className="stack-sm">
              <SectionHead eyebrow="recall" title={selected.pattern_name || selected.pattern_id} aside={<Pill tone="warn">{selected.interval_days}d interval</Pill>} />
              <p>{selected.recall_prompt || "State the invariant, then solve the variant."}</p>
              <CodeEditor value={code} onChange={setCode} language="python" placeholder="Write the variant solution from memory." />
              <Button onClick={() => complete(selected.id)} disabled={busy || !code.trim()}>Submit review</Button>
              {result && (
                <div className="stack-sm">
                  <TestResults report={result.tests as TestReport} />
                  <div className="row-meta">
                    <Pill tone="info">next in {result.next_review?.interval_days}d</Pill>
                    <Pill tone={result.mastery?.level === "mastered" ? "good" : ""}>{result.mastery?.level}</Pill>
                  </div>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
