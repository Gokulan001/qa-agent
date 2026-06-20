import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

export function StatTileSkeleton() {
  return (
    <div className="glass rounded-2xl p-5">
      <Skeleton className="h-3 w-20" />
      <Skeleton className="mt-4 h-8 w-24" />
      <Skeleton className="mt-2 h-3 w-16" />
    </div>
  );
}

export function StatTileGridSkeleton({ count = 5 }: { count?: number }) {
  return (
    <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
      {Array.from({ length: count }).map((_, i) => (
        <StatTileSkeleton key={i} />
      ))}
    </div>
  );
}

export function RunRowSkeleton() {
  return (
    <div className="glass flex items-center gap-4 rounded-xl p-4">
      <Skeleton className="size-2 rounded-full" />
      <Skeleton className="h-4 flex-1 max-w-64" />
      <Skeleton className="h-5 w-20 rounded-full" />
      <Skeleton className="h-4 w-12" />
    </div>
  );
}

export function RunListSkeleton({ count = 6 }: { count?: number }) {
  return (
    <div className="space-y-2">
      {Array.from({ length: count }).map((_, i) => (
        <RunRowSkeleton key={i} />
      ))}
    </div>
  );
}

export function CardSkeleton({ className }: { className?: string }) {
  return (
    <div className={cn("glass rounded-2xl p-5", className)}>
      <Skeleton className="h-4 w-32" />
      <Skeleton className="mt-4 h-3 w-full" />
      <Skeleton className="mt-2 h-3 w-4/5" />
      <Skeleton className="mt-2 h-3 w-3/5" />
    </div>
  );
}

export function TimelineSkeleton() {
  return (
    <div className="space-y-4">
      {Array.from({ length: 5 }).map((_, i) => (
        <div key={i} className="flex gap-4">
          <Skeleton className="size-9 rounded-full" />
          <div className="flex-1">
            <CardSkeleton />
          </div>
        </div>
      ))}
    </div>
  );
}
