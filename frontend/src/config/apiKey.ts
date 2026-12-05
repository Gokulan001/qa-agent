// The backend's API key. The user types it once and it is kept in this browser's localStorage.
// It is deliberately not an env variable: NEXT_PUBLIC_ values are copied into the public JavaScript.
const KEY = "qa.apiKey";
type Listener = () => void;
const listeners = new Set<Listener>();

export function getApiKey(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(KEY) || null;
}

export function setApiKey(value: string | null): void {
  if (typeof window === "undefined") return;
  if (value) window.localStorage.setItem(KEY, value);
  else window.localStorage.removeItem(KEY);
  listeners.forEach((l) => l());
}

export function subscribeApiKey(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
