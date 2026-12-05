import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, Empty, ErrorBox, Icon, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";
import type { Profile } from "../types";

const LANGUAGES = ["python", "javascript", "typescript", "java", "go", "cpp", "rust"];
const ROLES = ["backend", "frontend", "fullstack", "ml", "data"];

export function PlanView({ notify }: { notify: (message: string) => void }) {
  const profile = useApi<{ profile: Profile | null }>("/api/profile");
  const plan = useApi<{ plan: any }>("/api/plan");
  const [form, setForm] = useState<Profile>({
    target_role: "backend", seniority: "mid", companies: [], timeline_weeks: 6, weekly_hours: 8, language: "python",
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (profile.data?.profile) setForm({ ...form, ...profile.data.profile });
  }, [profile.data]);

  const save = async () => {
    setSaving(true);
    try {
      await api.put("/api/profile", { ...form, companies: form.companies || [] });
      notify("Goal saved.");
      profile.reload();
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setSaving(false);
    }
  };

  const generate = async () => {
    setSaving(true);
    try {
      await api.post("/api/plan/generate");
      notify("Plan generated from your goal and evidence.");
      plan.reload();
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setSaving(false);
    }
  };

  if (profile.loading && !profile.data) return <Spinner label="Reading your goal" />;
  if (profile.error) return <ErrorBox message={profile.error} />;

  const weeks = plan.data?.plan ? groupByWeek(plan.data.plan.items) : [];

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">plan</div>
          <h1>Your goal, then a plan by pattern</h1>
          <p className="lede">Target role, timeline and weekly hours become a pattern plan with prerequisites. The arithmetic is deterministic; the agent explains it.</p>
        </div>
      </div>

      <div className="two-col">
        <Card>
          <SectionHead eyebrow="goal" title="What are you preparing for?" />
          <div className="form-grid">
            <label>Target role
              <select value={form.target_role} onChange={(event) => setForm({ ...form, target_role: event.target.value })}>
                {ROLES.map((role) => <option key={role} value={role}>{role}</option>)}
              </select>
            </label>
            <label>Seniority
              <select value={form.seniority} onChange={(event) => setForm({ ...form, seniority: event.target.value })}>
                {["junior", "mid", "senior", "staff"].map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
            </label>
            <label>Timeline (weeks)
              <input type="number" min={1} max={52} value={form.timeline_weeks} onChange={(event) => setForm({ ...form, timeline_weeks: Number(event.target.value) })} />
            </label>
            <label>Weekly hours
              <input type="number" min={1} max={60} value={form.weekly_hours} onChange={(event) => setForm({ ...form, weekly_hours: Number(event.target.value) })} />
            </label>
            <label>Language
              <select value={form.language} onChange={(event) => setForm({ ...form, language: event.target.value })}>
                {LANGUAGES.map((language) => <option key={language} value={language}>{language}</option>)}
              </select>
            </label>
            <label>Interview date (optional)
              <input type="date" value={form.interview_date || ""} onChange={(event) => setForm({ ...form, interview_date: event.target.value || null })} />
            </label>
          </div>
          <div className="row-actions">
            <Button onClick={save} disabled={saving}>Save goal</Button>
            <Button variant="ghost" onClick={generate} disabled={saving}><Icon name="spark" size={14} /> Generate plan</Button>
          </div>
        </Card>

        <Card>
          <SectionHead eyebrow="current plan" title={plan.data?.plan ? `Plan v${plan.data.plan.version}` : "No plan yet"} aside={plan.data?.plan ? <Pill tone="good">{plan.data.plan.status}</Pill> : undefined} />
          {!plan.data?.plan ? (
            <Empty title="Set a goal first">Then generate a plan. It orders patterns by prerequisites and your evidence.</Empty>
          ) : (
            <div className="week-list">
              {weeks.map(([week, items]) => (
                <div key={week} className="week-block">
                  <div className="week-head"><strong>Week {week}</strong><span>{items.reduce((sum, item) => sum + item.target_minutes, 0)} min</span></div>
                  {items.map((item) => (
                    <div key={item.id} className="plan-row">
                      <span>{item.pattern_id}</span>
                      <span className="muted small">{item.target_minutes} min · {item.status}</span>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

function groupByWeek(items: any[]): [number, any[]][] {
  const groups = new Map<number, any[]>();
  for (const item of items) {
    const list = groups.get(item.week) || [];
    list.push(item);
    groups.set(item.week, list);
  }
  return [...groups.entries()].sort((a, b) => a[0] - b[0]);
}
