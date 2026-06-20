import type { Transition } from "framer-motion";

export const spring = {
  soft: { type: "spring", stiffness: 260, damping: 30, mass: 0.9 },
  snappy: { type: "spring", stiffness: 420, damping: 34 },
} satisfies Record<string, Transition>;

export const ease = {
  out: [0.16, 1, 0.3, 1] as [number, number, number, number],
};

export const duration = { fast: 0.18, base: 0.28, slow: 0.42 } as const;
