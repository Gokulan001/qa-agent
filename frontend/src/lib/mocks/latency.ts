// Simulated network jitter + an optional forced error to demo error states on demand.
export const MOCK_CONFIG = {
  minMs: 150,
  maxMs: 600,
  forceError: false,
};

export function mockDelay(): Promise<void> {
  const ms = MOCK_CONFIG.minMs + Math.random() * (MOCK_CONFIG.maxMs - MOCK_CONFIG.minMs);
  return new Promise((resolve) => setTimeout(resolve, ms));
}
