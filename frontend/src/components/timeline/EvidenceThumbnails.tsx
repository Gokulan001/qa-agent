"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState } from "react";

import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { artifactUrl } from "@/lib/api/endpoints";

export interface ThumbItem {
  artifact_id: string;
  label: string;
}

export function EvidenceThumbnails({ runId, items }: { runId: string; items: ThumbItem[] }) {
  const [openIndex, setOpenIndex] = useState<number | null>(null);

  if (items.length === 0) return null;

  const current = openIndex != null ? items[openIndex] : null;
  const go = (delta: number) => {
    if (openIndex == null) return;
    setOpenIndex((openIndex + delta + items.length) % items.length);
  };

  return (
    <>
      <div className="flex flex-wrap gap-2">
        {items.map((item, i) => (
          // eslint-disable-next-line @next/next/no-img-element
          <button
            key={item.artifact_id}
            type="button"
            onClick={() => setOpenIndex(i)}
            className="group relative overflow-hidden rounded-lg border border-white/10 transition-colors hover:border-brand-500/50"
          >
            <img
              src={artifactUrl(runId, item.artifact_id)}
              alt={item.label}
              className="h-20 w-32 object-cover"
            />
            <span className="text-charcoal-400 absolute inset-x-0 bottom-0 truncate bg-black/60 px-1.5 py-0.5 text-[9px]">
              {item.label}
            </span>
          </button>
        ))}
      </div>

      <Dialog open={openIndex != null} onOpenChange={(o) => !o && setOpenIndex(null)}>
        <DialogContent className="glass-strong max-w-4xl border-white/10">
          <DialogTitle className="font-mono text-xs">{current?.label}</DialogTitle>
          {current ? (
            <div className="relative">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={artifactUrl(runId, current.artifact_id)}
                alt={current.label}
                className="w-full rounded-lg"
              />
              {items.length > 1 ? (
                <>
                  <button
                    type="button"
                    onClick={() => go(-1)}
                    className="absolute left-2 top-1/2 flex size-9 -translate-y-1/2 items-center justify-center rounded-full bg-black/60 text-white backdrop-blur transition-colors hover:bg-black/80"
                    aria-label="Previous"
                  >
                    <ChevronLeft className="size-5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => go(1)}
                    className="absolute right-2 top-1/2 flex size-9 -translate-y-1/2 items-center justify-center rounded-full bg-black/60 text-white backdrop-blur transition-colors hover:bg-black/80"
                    aria-label="Next"
                  >
                    <ChevronRight className="size-5" />
                  </button>
                </>
              ) : null}
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </>
  );
}
