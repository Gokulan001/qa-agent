"use client";

import { useArtifactImage } from "@/lib/query/hooks";
import { cn } from "@/lib/utils";

/** A screenshot from the backend. Shows a placeholder while it loads, or a note if it cannot be loaded. */
export function ArtifactImage({
  runId,
  artifactId,
  alt,
  className,
}: {
  runId: string;
  artifactId: string;
  alt: string;
  className?: string;
}) {
  const { data, isError } = useArtifactImage(runId, artifactId);

  if (data) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={data} alt={alt} className={className} />;
  }

  return (
    <div
      role="img"
      aria-label={alt}
      className={cn(
        "text-charcoal-500 flex min-h-20 items-center justify-center bg-white/5 text-[10px]",
        !isError && "animate-pulse",
        className,
      )}
    >
      {isError ? "Image unavailable" : null}
    </div>
  );
}
