import { useEffect, useState } from "react";
import { api } from "./api";
import { Icon, Toast } from "./components";
import { href, navigate, parseRoute } from "./router";
import type { Route } from "./router";
import { TodayView } from "./views/Today";
import { PlanView } from "./views/Plan";
import { PracticeView } from "./views/Practice";
import { PatternsView } from "./views/Patterns";
import { ReviewView } from "./views/Review";
import { MockView } from "./views/Mock";
import { ReportView } from "./views/Report";
import { SettingsView } from "./views/Settings";
import { RunView } from "./views/Run";

const NAV = [
  { path: "/", label: "Today", icon: "sun" as const },
  { path: "/plan", label: "Plan", icon: "map" as const },
  { path: "/practice", label: "Practice", icon: "code" as const },
  { path: "/patterns", label: "Patterns", icon: "grid" as const },
  { path: "/review", label: "Review", icon: "repeat" as const },
  { path: "/mock", label: "Mock", icon: "mic" as const },
  { path: "/report", label: "Report", icon: "chart" as const },
];

function active(route: Route, path: string) {
  if (path === "/") return route.name === "today";
  return route.name === path.slice(1);
}

export default function App() {
  const [route, setRoute] = useState<Route>(parseRoute(window.location.hash));
  const [theme, setTheme] = useState(localStorage.getItem("pattern-theme") || "light");
  const [toast, setToast] = useState("");
  const [health, setHealth] = useState<any>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("pattern-theme", theme);
  }, [theme]);

  useEffect(() => {
    const onChange = () => { setRoute(parseRoute(window.location.hash)); window.scrollTo({ top: 0 }); };
    window.addEventListener("hashchange", onChange);
    if (!window.location.hash) window.location.hash = "#/";
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  useEffect(() => {
    let cancelled = false;
    const load = () => api.get<any>("/api/health").then((data) => { if (!cancelled) setHealth(data); }).catch(() => undefined);
    load();
    const timer = window.setInterval(load, 30000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, []);

  const notify = (message: string) => setToast(message);

  const view = (() => {
    switch (route.name) {
      case "today": return <TodayView notify={notify} />;
      case "plan": return <PlanView notify={notify} />;
      case "practice": return <PracticeView id={route.id} notify={notify} />;
      case "patterns": return <PatternsView id={route.id} />;
      case "review": return <ReviewView notify={notify} />;
      case "mock": return <MockView id={route.id} notify={notify} />;
      case "report": return <ReportView notify={notify} />;
      case "settings": return <SettingsView notify={notify} />;
      case "run": return <RunView id={route.id} notify={notify} />;
      default: return <TodayView notify={notify} />;
    }
  })();

  const model = health?.ai;
  const worker = health?.worker?.lease;

  return (
    <div className="app">
      <header className="topnav">
        <a className="topnav-brand" href={href("/")} aria-label="Pattern home">
          <span className="mark"><Icon name="spark" size={16} /></span>
          <span>
            <strong>Pattern</strong>{" "}
            <span>coach</span>
          </span>
        </a>
        <nav className="topnav-nav" aria-label="Primary">
          {NAV.map((item) => (
            <a key={item.path} href={href(item.path)} className={`nav-item ${active(route, item.path) ? "active" : ""}`}>
              <Icon name={item.icon} size={15} />
              <span>{item.label}</span>
            </a>
          ))}
        </nav>
        <div className="topnav-actions">
          <span className="top-status" title={model?.configured ? `Model ${model.model}` : "No model key: deterministic coaching"}>
            <i className={`dot ${model?.configured ? "on" : ""}`} />
            <span className="label">{model?.configured ? "model on" : "offline"}</span>
          </span>
          <span className="top-status" title={worker?.held ? "Worker running" : "Worker idle"}>
            <i className={`dot ${worker?.held ? "on" : ""}`} />
            <span className="label">{worker?.held ? "worker" : "worker idle"}</span>
          </span>
          <button className="icon-toggle" onClick={() => setTheme(theme === "light" ? "dark" : "light")} aria-label={theme === "light" ? "Switch to dark" : "Switch to light"}>
            <Icon name={theme === "light" ? "moon" : "sun"} size={15} />
          </button>
          <a className={`icon-toggle ${route.name === "settings" ? "active" : ""}`} href={href("/settings")} aria-label="Settings">
            <Icon name="settings" size={15} />
          </a>
        </div>
      </header>

      <main className="main">
        <div className="topbar">
          <div className="topbar-date">{new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}</div>
          <div className="topbar-actions">
            <button className="ask-chip" onClick={() => navigate("/practice")}>
              <Icon name="spark" size={14} /> What should I do today?
            </button>
          </div>
        </div>
        <div className="content">{view}</div>
      </main>
      <Toast message={toast} onDone={() => setToast("")} />
    </div>
  );
}
