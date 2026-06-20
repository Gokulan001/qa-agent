import type { Variants } from "framer-motion";

import { duration, ease } from "./transitions";

/** Page container — fades/rises in and staggers its children. */
export const pageEnter: Variants = {
  hidden: { opacity: 0, y: 8 },
  visible: {
    opacity: 1,
    y: 0,
    transition: {
      duration: duration.base,
      ease: ease.out,
      when: "beforeChildren",
      staggerChildren: 0.045,
    },
  },
};

export const fadeUp: Variants = {
  hidden: { opacity: 0, y: 10 },
  visible: { opacity: 1, y: 0, transition: { duration: duration.base, ease: ease.out } },
};

/** Stat tiles — staggered scale/opacity entry (pass index via `custom`). */
export const statTileEnter: Variants = {
  hidden: { opacity: 0, y: 12, scale: 0.98 },
  visible: (i = 0) => ({
    opacity: 1,
    y: 0,
    scale: 1,
    transition: { delay: i * 0.05, duration: duration.base, ease: ease.out },
  }),
};

/** List rows — enter + AnimatePresence exit on reorder/filter. */
export const listRow: Variants = {
  hidden: { opacity: 0, y: 6 },
  visible: (i = 0) => ({
    opacity: 1,
    y: 0,
    transition: { delay: Math.min(i * 0.025, 0.3), duration: 0.2, ease: ease.out },
  }),
  exit: { opacity: 0, y: -6, transition: { duration: 0.15 } },
};

/** Expandable panels — height-auto via AnimatePresence. */
export const expandPanel: Variants = {
  collapsed: { height: 0, opacity: 0 },
  open: {
    height: "auto",
    opacity: 1,
    transition: { height: { duration: duration.base, ease: ease.out }, opacity: { duration: 0.22 } },
  },
};

/** Timeline station markers — pop in by sequence. */
export const stationPop: Variants = {
  hidden: { opacity: 0, scale: 0.8 },
  visible: (i = 0) => ({
    opacity: 1,
    scale: 1,
    transition: { delay: 0.15 + i * 0.07, duration: 0.3, ease: ease.out },
  }),
};
