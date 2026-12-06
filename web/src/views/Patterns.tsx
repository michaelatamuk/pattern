import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, ErrorBox, MasteryBadge, MasteryCard, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import type { MasteryCard as MasteryCardType } from "../types";

const LEVELS = ["", "untested", "learning", "practiced", "transferred", "mastered"];

export function PatternsView({ id }: { id?: string }) {
  const list = useApi<{ patterns: MasteryCardType[]; edges: any[] }>("/api/patterns");
  const detail = useApi<MasteryCardType>(id ? `/api/patterns/${id}` : null);
  const [filter, setFilter] = useState("all");
  const [confidence, setConfidence] = useState<number | null>(null);
  const [override, setOverride] = useState("");
  const [note, setNote] = useState("");
  const [saved, setSaved] = useState("");
  const [busy, setBusy] = useState(false);

  const card = id ? detail.data : null;

  useEffect(() => {
    if (!card) return;
    setConfidence(card.user_confidence ?? null);
    setOverride(card.user_override_level ?? "");
    setNote(card.note ?? "");
  }, [id, card?.user_confidence, card?.user_override_level, card?.note]);

  const saveNote = async () => {
    if (!id) return;
    setBusy(true);
    try {
      await api.put(`/api/patterns/${id}/note`, {
        user_confidence: confidence,
        user_override_level: override,
        note,
      });
      setSaved("Saved. Your read sits next to the computed level.");
      detail.reload();
    } catch (reason) {
      setSaved(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (list.loading && !list.data) return <Spinner label="Loading pattern graph" />;
  if (list.error) return <ErrorBox message={list.error} />;

  if (id) {
    if (detail.loading && !detail.data) return <Spinner label="Loading pattern" />;
    if (detail.error) return <ErrorBox message={detail.error} />;
    if (!card) return null;
    return (
      <div className="stack">
        <div className="hero">
          <div>
            <div className="eyebrow">{card.pattern.family || "pattern"}</div>
            <h1>{card.pattern.name}</h1>
            <p className="lede">{card.pattern.description}</p>
          </div>
          <MasteryBadge level={card.level} score={card.score} />
        </div>
        <div className="two-col">
          <MasteryCard card={card} />
          <Card>
            <SectionHead eyebrow="practice set" title="Problems and variants" />
            <div className="stack-sm">
              {card.problems?.map((problem) => (
                <div key={problem.id} className="plan-row">
                  <span>{problem.title}</span>
                  <Pill>{problem.difficulty}</Pill>
                </div>
              ))}
              {card.variants?.map((variant) => (
                <div key={variant.id} className="plan-row">
                  <span>Variant: {variant.surface}</span>
                  <Pill tone="warn">transfer</Pill>
                </div>
              ))}
            </div>
          </Card>
        </div>
        <Card>
          <SectionHead
            eyebrow="your read"
            title="Confidence and override"
            aside={<Pill>not evidence</Pill>}
          />
          <div className="form-grid">
            <label>Confidence (1–5, 0 = not set)
              <input
                type="range"
                min={0}
                max={5}
                value={confidence ?? 0}
                onChange={(event) => setConfidence(Number(event.target.value) || null)}
              />
            </label>
            <label>Your override
              <select value={override} onChange={(event) => setOverride(event.target.value)}>
                {LEVELS.map((level) => (
                  <option key={level || "none"} value={level}>{level || "no override"}</option>
                ))}
              </select>
            </label>
            <label className="wide">Note
              <textarea rows={2} value={note} onChange={(event) => setNote(event.target.value)} placeholder="What feels shaky? What would prove it?" />
            </label>
          </div>
          <div className="row-actions">
            <Button onClick={saveNote} disabled={busy}>Save my read</Button>
            {saved && <span className="muted small">{saved}</span>}
          </div>
          <p className="muted small">
            The computed level never changes. Your override is shown next to it and is not evidence.
          </p>
        </Card>

        <Card>
          <SectionHead eyebrow="evidence" title="What is behind this level" />
          {card.components.length === 0 ? <p className="muted">No evidence yet. Practice this pattern to start.</p> : (
            <div className="receipts">
              {card.components.map((component) => (
                <div key={`${component.evidence_id}-${component.kind}`} className="receipt">
                  <code>{component.evidence_id.slice(-8)}</code>
                  <strong>{component.kind.replace(/_/g, " ")}</strong>
                  <span>{component.weight} × {Math.round(component.quality * 100)}%</span>
                  <b>{component.contribution}</b>
                </div>
              ))}
            </div>
          )}
          {card.reasons.length > 0 && <ul className="reasons">{card.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>}
        </Card>
      </div>
    );
  }

  const patterns = (list.data?.patterns || []).filter((card) => filter === "all" || card.pattern.family === filter || card.level === filter);
  const families = [...new Set((list.data?.patterns || []).map((card) => card.pattern.family).filter(Boolean))] as string[];

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">pattern graph</div>
          <h1>Learn the pattern, not the problem number</h1>
          <p className="lede">Eighteen patterns with prerequisite edges. Your level is projected from evidence, not from a streak.</p>
        </div>
      </div>
      <div className="filter-row">
        {["all", ...families, "mastered", "learning"].map((value) => (
          <button key={value} className={`chip ${filter === value ? "active" : ""}`} onClick={() => setFilter(value)}>{value}</button>
        ))}
      </div>
      <div className="pattern-grid">
        {patterns.map((card) => (
          <button key={card.pattern.id} className="pattern-tile" onClick={() => navigate(`/patterns/${card.pattern.id}`)}>
            <div className="pattern-tile-head">
              <div>
                <div className="eyebrow">{card.pattern.family}</div>
                <h3>{card.pattern.name}</h3>
              </div>
              <MasteryBadge level={card.level} score={card.score} />
            </div>
            <div className="bar"><span style={{ width: `${Math.round(card.score * 100)}%` }} /></div>
            <div className="muted small">
              {card.evidence_count === 0
                ? "no evidence yet — start with the dojo"
                : `${card.evidence_count} evidence · ${card.reasons[0] || "no blockers recorded"}`}
            </div>
          </button>
        ))}
      </div>
      {patterns.length === 0 && <Card><p className="muted">No patterns match this filter.</p></Card>}
    </div>
  );
}
