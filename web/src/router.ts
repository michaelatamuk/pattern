export type Route =
  | { name: "today" }
  | { name: "plan" }
  | { name: "practice"; id?: string }
  | { name: "patterns"; id?: string }
  | { name: "review" }
  | { name: "mock"; id?: string }
  | { name: "report" }
  | { name: "settings" }
  | { name: "run"; id: string };

export function parseRoute(hash: string): Route {
  const path = (hash || "#/").replace(/^#/, "").split("?")[0] || "/";
  const parts = path.split("/").filter(Boolean);
  if (parts.length === 0) return { name: "today" };
  const [head, id] = parts;
  switch (head) {
    case "plan": return { name: "plan" };
    case "practice": return { name: "practice", id };
    case "patterns": return { name: "patterns", id };
    case "review": return { name: "review" };
    case "mock": return { name: "mock", id };
    case "report": return { name: "report" };
    case "settings": return { name: "settings" };
    case "run": return { name: "run", id: id || "" };
    default: return { name: "today" };
  }
}

export function navigate(path: string) {
  window.location.hash = path.startsWith("#") ? path : `#${path}`;
}

export function href(path: string) {
  return `#${path}`;
}
