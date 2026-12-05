import { useState } from "react";
import { Card, ErrorBox, MasteryBadge, MasteryCard, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";
import { navigate } from "../router";
import type { MasteryCard as MasteryCardType } from "../types";

export function PatternsView({ id }: { id?: string }) {
  const list = useApi<{ patterns: MasteryCardType[]; edges: any[] }>("/api/patterns");
  const detail = useApi<MasteryCardType>(id ? `/api/patterns/${id}` : null);
  const [filter, setFilter] = useState("all");

  if (list.loading && !list.data) return <Spinner label="Loading pattern graph" />;
  if (list.error) return <ErrorBox message={list.error} />;

  if (id) {
    if (detail.loading && !detail.data) return <Spinner label="Loading pattern" />;
    if (detail.error) return <ErrorBox message={detail.error} />;
    const card = detail.data;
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
          <SectionHead eyebrow="evidence" title="What is behind this level" />
          {card.components.length === 0 ? <p className="muted">No evidence yet. Practice this pattern to start.</p> : (
            <table className="data-table">
              <thead><tr><th>Evidence</th><th>Kind</th><th>Weight</th><th>Quality</th><th>Contribution</th></tr></thead>
              <tbody>
                {card.components.map((component) => (
                  <tr key={`${component.evidence_id}-${component.kind}`}>
                    <td><code>{component.evidence_id.slice(-8)}</code></td>
                    <td>{component.kind.replace(/_/g, " ")}</td>
                    <td>{component.weight}</td>
                    <td>{Math.round(component.quality * 100)}%</td>
                    <td>{component.contribution}</td>
                  </tr>
                ))}
              </tbody>
            </table>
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
          <p className="lede">Eighteen patterns with prerequisite edges. Mastery is projected from evidence, not from a streak.</p>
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
            <div className="muted small">{card.evidence_count} evidence · {card.reasons[0] || "no blockers recorded"}</div>
          </button>
        ))}
      </div>
      {patterns.length === 0 && <Card><p className="muted">No patterns match this filter.</p></Card>}
    </div>
  );
}
