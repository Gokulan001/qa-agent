// Single, validated source for client env. Parsed once.
const parseBool = (value: string | undefined, fallback: boolean): boolean => {
  if (value == null || value === "") return fallback;
  return value === "true" || value === "1";
};

export const env = {
  /** FastAPI base URL (used only when mocks are off). Baked in at build time, so set it before `next build`. */
  apiBaseUrl: (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, ""),
  /** Mock mode is the default demo substrate — see plan §Mock strategy. */
  useMocks: parseBool(process.env.NEXT_PUBLIC_USE_MOCKS, true),
} as const;
