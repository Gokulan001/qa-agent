export function formatPercent(n: number, digits = 0): string {
  return `${n.toFixed(digits)}%`;
}

export function formatCount(n: number): string {
  return n.toLocaleString();
}

export function truncateId(id: string, head = 10): string {
  return id.length > head + 2 ? `${id.slice(0, head)}…` : id;
}
