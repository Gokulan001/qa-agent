"use client";

import { motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import Link from "next/link";

import { statTileEnter } from "@/motion/variants";
import { cn } from "@/lib/utils";

import { GlassCard } from "./GlassCard";

export function StatTile({
  label,
  value,
  sub,
  icon: Icon,
  accent,
  href,
  index = 0,
}: {
  label: string;
  value: React.ReactNode;
  sub?: React.ReactNode;
  icon?: LucideIcon;
  accent?: boolean;
  href?: string;
  index?: number;
}) {
  const card = (
    <GlassCard interactive className={cn("h-full p-5", accent && "glow-accent")}>
        <div className="flex items-center justify-between">
          <span className="text-charcoal-400 text-[11px] font-medium uppercase tracking-wider">
            {label}
          </span>
          {Icon ? (
            <Icon className={cn("size-4", accent ? "text-brand-400" : "text-charcoal-500")} />
          ) : null}
        </div>
        <div
          className={cn(
            "mt-3 text-3xl font-semibold tracking-tight tabular-nums",
            accent && "text-gradient-brand",
          )}
        >
          {value}
        </div>
        {sub ? <div className="text-charcoal-400 mt-1 text-xs">{sub}</div> : null}
      </GlassCard>
  );

  return (
    <motion.div variants={statTileEnter} custom={index} initial="hidden" animate="visible">
      {href ? (
        <Link href={href} className="block h-full" target={href.startsWith("http") ? "_blank" : undefined} rel={href.startsWith("http") ? "noopener noreferrer" : undefined}>
          {card}
        </Link>
      ) : (
        card
      )}
    </motion.div>
  );
}
