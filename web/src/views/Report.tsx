import { useState } from "react";
import { api, errorMessage } from "../api";
import { ApprovalCard, Button, Card, Empty, ErrorBox, Icon, MasteryBadge, Metric, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";
import type { Approval, Report } from "../types";

export function ReportView({ notify }: { notify: (message: string) => void }) {
  const report = useApi<{ report: Report | null }>("/api/report");
  const approvals = useApi<{ approvals: Approval[] }>("/api/approvals?limit=50");
  const [filename, setFilename] = useState("pattern-report.md");
  const [busy, setBusy] = useState(false);

  const draft = async () => {
    setBusy(true);
    try {
      await api.post("/api/report/draft");
      report.reload();
      notify("Report drafted from the evidence ledger.");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const requestExport = async (reportId: string) => {
    setBusy(true);
    try {
      await api.post("/api/report/export", { report_id: reportId, filename });
      approvals.reload();
      report.reload();
      notify("Export approval requested. Approve the exact payload below.");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const decide = async (approvalId: string, decision: "approved" | "rejected") => {
    setBusy(true);
    try {
      await api.post(`/api/approvals/${approvalId}/decide`, { decision, note: "" });
      approvals.reload();
      report.reload();
      notify(`Approval ${decision}.`);
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const execute = async (approvalId: string) => {
    setBusy(true);
    try {
      const result = await api.post<any>(`/api/approvals/${approvalId}/execute`);
      approvals.reload();
      report.reload();
      notify(`Executed: ${result.executed}`);
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (report.loading && !report.data) return <Spinner label="Loading report" />;
  if (report.error) return <ErrorBox message={report.error} />;
  const current = report.data?.report || null;
  const payload = current?.payload || {};
  const readiness = payload.readiness || {};
  const metrics = payload.metrics || {};

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">evidence report</div>
          <h1>Evidence first, narrative second</h1>
          <p className="lede">Every claim links to evidence. Numbers must appear in the evidence or the claim is rejected. Export is a hash-bound human approval.</p>
        </div>
        <div className="row-actions">
          <Button variant="ghost" onClick={draft} disabled={busy}><Icon name="refresh" size={14} /> Draft from evidence</Button>
          {current && <Button onClick={() => requestExport(current.id)} disabled={busy}><Icon name="file" size={14} /> Request export</Button>}
        </div>
      </div>

      {!current ? (
        <Card><Empty title="No report yet" action={<Button onClick={draft} disabled={busy}>Draft a report</Button>}>Practice first; the report is only as good as the evidence.</Empty></Card>
      ) : (
        <>
          <div className="metrics-row">
            <Metric label="readiness" value={`${readiness.score ?? 0}/100`} hint={readiness.label} />
            <Metric label="patterns mastered" value={metrics.patterns_mastered ?? 0} />
            <Metric label="transfer rate" value={`${metrics.transfer_rate ?? 0}%`} />
            <Metric label="evidence items" value={metrics.evidence_count ?? 0} />
          </div>
          <Card>
            <SectionHead eyebrow="patterns" title="Levels and claims" aside={<Pill tone="info">{current.status}</Pill>} />
            <div className="claim-list">
              {(payload.patterns || []).map((card: any) => (
                <div key={card.pattern_id} className="claim-card">
                  <div className="claim-head">
                    <div>
                      <strong>{card.name}</strong>
                      <div className="muted small">{card.evidence_count} evidence item(s)</div>
                    </div>
                    <div className="claim-badges">
                      <MasteryBadge level={card.level} />
                      <span className={`stamp ${card.validation}`}>{card.validation === "needs_review" ? "needs review" : card.validation}</span>
                    </div>
                  </div>
                  <div className="bar"><span style={{ width: `${Math.round((card.score || 0) * 100)}%` }} /></div>
                  <p className="claim-text">{card.claim}</p>
                  {card.reasons?.length ? (
                    <ul className="reasons">{card.reasons.slice(0, 2).map((reason: string) => <li key={reason}>{reason}</li>)}</ul>
                  ) : null}
                </div>
              ))}
              {(payload.patterns || []).length === 0 && <p className="muted">No pattern has evidence yet.</p>}
            </div>
            <div className="muted small">{payload.note}</div>
          </Card>
          <Card>
            <SectionHead eyebrow="export" title="Request an export" />
            <div className="row-actions">
              <input value={filename} onChange={(event) => setFilename(event.target.value)} aria-label="Export file name" />
              <Button onClick={() => requestExport(current.id)} disabled={busy}>Request export approval</Button>
            </div>
            <p className="muted small">The approval is bound to this report hash and file name. A changed payload invalidates it. Execution writes only inside the exports directory.</p>
          </Card>
        </>
      )}

      <Card>
        <SectionHead eyebrow="approvals" title="Human decisions" />
        {approvals.loading && !approvals.data ? <Spinner label="Loading approvals" /> : null}
        {approvals.data?.approvals?.length ? (
          <div className="stack-sm">
            {approvals.data.approvals.map((approval) => (
              <ApprovalCard key={approval.id} approval={approval} busy={busy} onDecide={(decision) => decide(approval.id, decision)} onExecute={() => execute(approval.id)} />
            ))}
          </div>
        ) : <p className="muted">No approvals yet.</p>}
      </Card>
    </div>
  );
}
