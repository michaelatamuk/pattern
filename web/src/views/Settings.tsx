import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";import { Button, Card, ErrorBox, Icon, Pill, SectionHead, Spinner } from "../components";
import { useApi } from "../hooks";

export function SettingsView({ notify }: { notify: (message: string) => void }) {
  const settings = useApi<any>("/api/settings");
  const doctor = useApi<any>("/api/doctor");
  const [scopes, setScopes] = useState<string[]>(["exports", "logs", "database"]);
  const [busy, setBusy] = useState(false);
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [modelName, setModelName] = useState("");
  const [testResult, setTestResult] = useState<any>(null);

  useEffect(() => {
    if (!settings.data?.model) return;
    setBaseUrl((current) => current || settings.data.model.base_url || "");
    setModelName((current) => current || settings.data.model.model || "");
  }, [settings.data]);

  const saveModel = async () => {
    setBusy(true);
    try {
      await api.put("/api/settings/model", { api_key: apiKey, base_url: baseUrl, model: modelName });
      setApiKey("");
      settings.reload();
      notify("Model settings saved. New runs will use them.");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const removeModel = async () => {
    setBusy(true);
    try {
      await api.del("/api/settings/model");
      setTestResult(null);
      settings.reload();
      notify("Saved key removed. Pattern is offline again.");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

  const testModel = async () => {
    setBusy(true);
    setTestResult(null);
    try {
      const result = await api.post<any>("/api/settings/model/test");
      setTestResult(result);
      notify(result.ok ? `Model answered in ${result.latency_ms} ms.` : "Model check failed.");
    } catch (reason) {
      notify(errorMessage(reason));
    } finally {
      setBusy(false);
    }
  };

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
          <p className="lede">Your code, explanations and evidence stay on this machine. A model key is optional: add it here and it is encrypted with a local key, or use an environment variable.</p>
        </div>
      </div>

      <div className="two-col">
        <Card>
          <SectionHead eyebrow="model" title="Connect a coach model" aside={<Pill tone={model.key_configured ? "good" : "warn"}>{model.key_configured ? "configured" : "offline"}</Pill>} />
          <p className="muted small">
            Optional. Without a model, the dojo, judge, reviews, mastery and reports still work offline.
            A model adds hint phrasing, variant drafts and mock follow-ups.
          </p>
          <div className="form-grid">
            <label>Base URL
              <input value={baseUrl} onChange={(event) => setBaseUrl(event.target.value)} placeholder="https://api.openai.com/v1" />
            </label>
            <label>Model
              <input value={modelName} onChange={(event) => setModelName(event.target.value)} placeholder="gpt-4o-mini" />
            </label>
            <label className="wide">API key
              <input
                type="password"
                autoComplete="off"
                value={apiKey}
                onChange={(event) => setApiKey(event.target.value)}
                placeholder={model.secret?.configured ? `saved ····${model.secret?.hint || ""}` : "sk-…"}
              />
            </label>
          </div>
          <div className="row-actions">
            <Button onClick={saveModel} disabled={busy}>Save and use</Button>
            <Button variant="ghost" onClick={testModel} disabled={busy || !model.key_configured}>
              Test connection
            </Button>
            {model.secret?.source === "local" && (
              <Button variant="danger" onClick={removeModel} disabled={busy}>Remove saved key</Button>
            )}
          </div>
          {testResult && (
            <div className={`dojo-feedback ${testResult.ok ? "ok" : "bad"}`} role="status">
              <Icon name={testResult.ok ? "check" : "alert"} size={15} />
              <span>
                {testResult.ok
                  ? `${testResult.model} answered “${testResult.reply || "ok"}” in ${testResult.latency_ms} ms.`
                  : testResult.error}
              </span>
            </div>
          )}
          <div className="muted small">
            {model.secret?.source === "environment"
              ? `Using ${model.key_env} from the environment.`
              : model.secret?.source === "local"
                ? `Saved locally, encrypted with this data home's key. Updated ${model.secret?.updated_at || ""}.`
                : "No key saved. Pattern stays offline."}
          </div>
          <details className="raw">
            <summary>Use an environment variable instead</summary>
            <pre>{`PowerShell\n  $env:${model.key_env}="sk-…"\n  pattern serve\n\nbash\n  export ${model.key_env}=sk-…\n  pattern serve`}</pre>
            <p className="muted small">An environment key wins over the saved one and is never written to disk by Pattern.</p>
          </details>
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
