// Runtime-switchable data source. Defaults to the env flag, overridable at
// runtime (persisted in localStorage) via the top-bar toggle.
import { env } from "./env";

const KEY = "qa.useMocks";
type Listener = () => void;
const listeners = new Set<Listener>();

export function getUseMocks(): boolean {
  if (typeof window === "undefined") return env.useMocks;
  const v = window.localStorage.getItem(KEY);
  return v == null ? env.useMocks : v === "true";
}

export function setUseMocks(value: boolean): void {
  if (typeof window !== "undefined") window.localStorage.setItem(KEY, String(value));
  listeners.forEach((l) => l());
}

export function subscribeDataSource(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
