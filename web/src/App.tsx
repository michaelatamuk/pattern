import { useEffect, useState } from "react";
import { Icon, Toast } from "./components";
import { href, parseRoute } from "./router";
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
          <button className="icon-toggle" onClick={() => setTheme(theme === "light" ? "dark" : "light")} aria-label={theme === "light" ? "Switch to dark" : "Switch to light"}>
            <Icon name={theme === "light" ? "moon" : "sun"} size={15} />
          </button>
          <a className={`icon-toggle ${route.name === "settings" ? "active" : ""}`} href={href("/settings")} aria-label="Settings">
            <Icon name="settings" size={15} />
          </a>
        </div>
      </header>

      <main className="main">
        <div className="content">{view}</div>
      </main>
      <Toast message={toast} onDone={() => setToast("")} />
    </div>
  );
}
