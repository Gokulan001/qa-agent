import { RunListSkeleton } from "@/components/feedback/Skeletons";
import { Skeleton } from "@/components/ui/skeleton";

export default function Loading() {
  return (
    <div className="space-y-6">
      <div>
        <Skeleton className="h-8 w-28" />
        <Skeleton className="mt-2 h-4 w-48" />
      </div>
      <RunListSkeleton count={6} />
    </div>
  );
}
