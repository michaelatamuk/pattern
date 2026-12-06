import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, Icon, Pill } from "../components";

type Question = { problem_id: string; prompt: string; options: string[] };

/** Mixed warm-up: name the pattern, not the problem. */
export function DrillCard({ notify }: { notify: (message: string) => void }) {
  const [questions, setQuestions] = useState<Question[]>([]);
  const [index, setIndex] = useState(0);
  const [feedback, setFeedback] = useState<any>(null);
  const [score, setScore] = useState({ right: 0, answered: 0 });
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const data = await api.get<{ questions: Question[] }>("/api/drill?count=5");
      setQuestions(data.questions);
      setIndex(0);
      setFeedback(null);
      setScore({ right: 0, answered: 0 });
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const current = questions[index];

  const choose = async (patternId: string) => {
    if (!current || feedback) return;
    setBusy(true);
    try {
      const result = await api.post<any>("/api/drill/answer", {
        problem_id: current.problem_id,
        pattern_id: patternId,
      });
      setFeedback(result);
      setScore((value) => ({ right: value.right + (result.correct ? 1 : 0), answered: value.answered + 1 }));
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (loading && questions.length === 0) return null;
  if (questions.length === 0) return null;

  const done = index >= questions.length;

  return (
    <Card>
      <div className="drill-head">
        <div>
          <div className="eyebrow">warm-up · which pattern?</div>
          <h2>Name the tool, not the problem</h2>
        </div>
        <Pill tone={done ? "good" : "info"}>
          {done ? `${score.right}/${score.answered} right` : `${index + 1} / ${questions.length}`}
        </Pill>
      </div>

      {done ? (
        <div className="stack-sm">
          <p className="muted">
            {score.right === score.answered
              ? "Clean sweep. The pattern is becoming visible."
              : "Not a score to chase: a wrong pick is useful information about which surface still blurs."}
          </p>
          <div className="row-actions">
            <Button variant="ghost" onClick={load}>Another five</Button>
          </div>
        </div>
      ) : (
        <div className="stack-sm">
          <p className="drill-prompt">{current.prompt}</p>
          <div className="dojo-options">
            {current.options.map((option, index) => (
              <button
                key={option}
                aria-label={option.replace(/-/g, " ")}
                className={`dojo-option ${feedback ? (feedback.pattern_id === option ? "is-right" : "is-dim") : ""}`}
                onClick={() => choose(option)}
                disabled={busy || Boolean(feedback)}
              >
                <span className="dojo-option-key" aria-hidden="true">{String.fromCharCode(65 + index)}</span>
                {option.replace(/-/g, " ")}
              </button>
            ))}
          </div>
          {feedback && (
            <div className={`dojo-feedback ${feedback.correct ? "ok" : "bad"}`} role="status">
              <Icon name={feedback.correct ? "check" : "alert"} size={15} />
              <span>
                {feedback.correct ? "Right. " : `It is ${feedback.pattern_name}. `}
                {feedback.why}
              </span>
            </div>
          )}
          {feedback && (
            <div className="row-actions">
              <Button onClick={() => { setFeedback(null); setIndex(index + 1); }}>
                {index + 1 === questions.length ? "See the result" : "Next"}
              </Button>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
