import { useState } from "react";
import { api, errorMessage } from "../api";
import { Button, Card, ErrorBox, Icon, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";

export function SettingsView({ notify }: { notify: (message: string) => void }) {
  const settings = useApi<any>("/api/settings");
  const doctor = useApi<any>("/api/doctor");
  const [scopes, setScopes] = useState<string[]>(["exports", "logs", "database"]);
  const [busy, setBusy] = useState(false);

  const run = async (label: string, fn: () => Promise<any>) => {
    setBusy(true);
    try {
      const result = await fn();
      notify(`${label}: ${typeof result === "string" ? result : JSON.stringify(result).slice(0, 180)}`);
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  if (settings.loading && !settings.data) return <Spinner label="Loading settings" />;
  if (settings.error) return <ErrorBox message={settings.error} />;
  const model = settings.data?.model || {};
  const data = doctor.data || {};

  return (
    <div className="stack">
      <div className="hero">
        <div>
          <div className="eyebrow">settings</div>
          <h1>Local-first, no account</h1>
          <p className="lede">Your code, explanations and evidence stay on this machine. The model key is read from the environment and never returned.</p>
        </div>
      </div>

      <div className="two-col">
        <Card>
          <SectionHead eyebrow="model" title="Coach model" aside={<Pill tone={model.key_configured ? "good" : "warn"}>{model.key_configured ? "configured" : "offline"}</Pill>} />
          <table className="data-table">
            <tbody>
              <tr><th>Provider</th><td>{model.provider}</td></tr>
              <tr><th>Model</th><td>{model.model}</td></tr>
              <tr><th>Base URL</th><td>{model.base_url}</td></tr>
              <tr><th>Key env</th><td><code>{model.key_env}</code></td></tr>
              <tr><th>Key</th><td>{model.key_configured ? "configured (hint only)" : "missing"}</td></tr>
            </tbody>
          </table>
          <p className="muted small">Set the key in your shell or service environment. Pattern never stores it in the database or logs.</p>
        </Card>

        <Card>
          <SectionHead eyebrow="runtime" title="Doctor" aside={<Pill tone={data.ok ? "good" : "warn"}>{data.ok ? "healthy" : "check"}</Pill>} />
          <table className="data-table">
            <tbody>
              <tr><th>Version</th><td>{data.version}</td></tr>
              <tr><th>Python</th><td className="wrap">{String(data.python || "").split("\n")[0]}</td></tr>
              <tr><th>Platform</th><td>{data.platform}</td></tr>
              <tr><th>Home</th><td className="wrap">{data.home}</td></tr>
              <tr><th>Schema</th><td>{data.schema?.current} / {data.schema?.latest}</td></tr>
              <tr><th>Database</th><td>{data.database?.dialect} · {data.database?.ok ? "ok" : "error"}</td></tr>
              <tr><th>Web build</th><td>{data.static_build ? "present" : "missing"}</td></tr>
              <tr><th>Worker</th><td>{data.worker?.lease?.held ? "running" : "idle"}</td></tr>
            </tbody>
          </table>
        </Card>
      </div>

      <div className="two-col">
        <Card>
          <SectionHead eyebrow="data" title="Backup and export" />
          <p className="muted">A backup checkpoints WAL first. Export writes a JSON archive of your local data, excluding secrets.</p>
          <div className="row-actions">
            <Button variant="ghost" disabled={busy} onClick={() => run("Backup", () => api.post("/api/data/backup"))}><Icon name="shield" size={14} /> Backup database</Button>
            <Button variant="ghost" disabled={busy} onClick={() => run("Export", () => api.post("/api/data/export"))}><Icon name="file" size={14} /> Export data</Button>
          </div>
        </Card>

        <Card>
          <SectionHead eyebrow="destructive" title="Delete local data" aside={<Pill tone="bad">approval required</Pill>} />
          <p className="muted">Deletion is an outbound action: request it, then a human approves the exact scope. The catalogue is kept; your profile, sessions, evidence, reports and agent runs are removed.</p>
          {["database", "exports", "logs", "backups"].map((scope) => (
            <label key={scope} className="check-row">
              <input type="checkbox" checked={scopes.includes(scope)} onChange={(event) => setScopes(event.target.checked ? [...scopes, scope] : scopes.filter((item) => item !== scope))} />
              {scope}
            </label>
          ))}
          <Button variant="danger" disabled={busy || scopes.length === 0} onClick={() => run("Delete request", () => api.post("/api/data/delete-request", { scopes }))}>Request deletion</Button>
          <p className="muted small">Approve and execute it on the Report page under Approvals.</p>
        </Card>
      </div>

      <Card>
        <SectionHead eyebrow="privacy" title="What leaves this machine" />
        <ul className="privacy-list">
          <li>Nothing, unless you configure a model. Then the prompts you trigger (hint phrasing, explanation feedback, variant generation, mock turns) are sent to the provider you configured.</li>
          <li>Problem text imported from a URL is fetched once from the URL you paste. Pattern never crawls a site.</li>
          <li>Code execution is local, in a temporary directory with a timeout, environment allowlist and output cap. It is a reliability boundary, not a container-grade sandbox.</li>
          <li>Logs redact secrets. Traces are retained for {settings.data?.retention_days ?? 30} days by default.</li>
        </ul>
      </Card>
    </div>
  );
}
