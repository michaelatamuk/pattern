import { useCallback, useEffect, useState } from "react";
import { ApiError, api, errorMessage } from "./api";

export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [errorStatus, setErrorStatus] = useState(0);
  const [loading, setLoading] = useState(Boolean(path));
  const [tick, setTick] = useState(0);

  const reload = useCallback(() => setTick((value) => value + 1), []);

  useEffect(() => {
    if (!path) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    api.get<T>(path)
      .then((result) => {
        if (!cancelled) { setData(result); setError(""); setErrorStatus(0); }
      })
      .catch((reason) => {
        if (!cancelled) {
          setError(errorMessage(reason));
          setErrorStatus(reason instanceof ApiError ? reason.status : 0);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [path, tick]);

  // Counts can change while the tab is in the background (worker, another window).
  useEffect(() => {
    if (!path) return;
    const refresh = () => setTick((value) => value + 1);
    const onVisibility = () => { if (!document.hidden) refresh(); };
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [path]);

  return { data, error, errorStatus, loading, reload, setData };
}

export function useLocalState<T>(key: string, initial: T) {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = localStorage.getItem(key);
      return raw ? (JSON.parse(raw) as T) : initial;
    } catch {
      return initial;
    }
  });
  useEffect(() => {
    localStorage.setItem(key, JSON.stringify(value));
  }, [key, value]);
  return [value, setValue] as const;
}
