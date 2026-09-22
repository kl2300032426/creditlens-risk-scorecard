import { useSyncExternalStore } from "react";

const listeners = new Set();
const read = () => document.documentElement.dataset.theme || "dark";

export function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem("theme", theme); } catch { /* private mode */ }
  listeners.forEach((fn) => fn());
}

export function useTheme() {
  const theme = useSyncExternalStore(
    (fn) => { listeners.add(fn); return () => listeners.delete(fn); }, read, () => "dark");
  return [theme, setTheme];
}
