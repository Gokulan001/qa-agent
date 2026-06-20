// Premium-looking SVG screenshot placeholders, labeled by artifact id. Returned as data URLs.
export function mockArtifactUrl(_runId: string, artifactId: string): string {
  const isFail = artifactId.includes("fail");
  const accent = isFail ? "#f43f5e" : "#7c6cf0";
  const label = artifactId.replace(/_/g, " ");
  const svg = `
<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="800" viewBox="0 0 1280 800">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0e0e14"/>
      <stop offset="1" stop-color="#16161f"/>
    </linearGradient>
    <linearGradient id="acc" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="${accent}"/>
      <stop offset="1" stop-color="#a78bfa"/>
    </linearGradient>
  </defs>
  <rect width="1280" height="800" fill="url(#bg)"/>
  <rect x="0" y="0" width="1280" height="56" fill="#1c1c26"/>
  <circle cx="28" cy="28" r="7" fill="#f43f5e"/>
  <circle cx="52" cy="28" r="7" fill="#f59e0b"/>
  <circle cx="76" cy="28" r="7" fill="#22c55e"/>
  <rect x="120" y="16" width="760" height="24" rx="12" fill="#0e0e14"/>
  <text x="140" y="33" fill="#6b6b7b" font-family="monospace" font-size="13">localhost:3000 — FlavorJet</text>
  <rect x="80" y="120" width="520" height="40" rx="8" fill="#22222e"/>
  <rect x="80" y="190" width="1120" height="280" rx="14" fill="#1a1a24" stroke="#2a2a38"/>
  <rect x="80" y="500" width="540" height="180" rx="14" fill="#1a1a24" stroke="#2a2a38"/>
  <rect x="660" y="500" width="540" height="180" rx="14" fill="#1a1a24" stroke="#2a2a38"/>
  <rect x="80" y="120" width="6" height="560" rx="3" fill="url(#acc)"/>
  <text x="640" y="745" fill="${accent}" font-family="monospace" font-size="22" text-anchor="middle" font-weight="bold">${label}</text>
  <text x="640" y="775" fill="#54546a" font-family="monospace" font-size="13" text-anchor="middle">captured evidence · mock</text>
</svg>`.trim();
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}
