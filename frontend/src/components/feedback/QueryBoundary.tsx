"use client";

import type { UseQueryResult } from "@tanstack/react-query";

import { friendlyMessage } from "@/lib/api/ApiError";

import { ErrorState } from "./ErrorState";

export function QueryBoundary<T>({
  query,
  skeleton,
  children,
}: {
  query: UseQueryResult<T>;
  skeleton: React.ReactNode;
  children: (data: T) => React.ReactNode;
}) {
  if (query.isPending) return <>{skeleton}</>;
  if (query.isError) {
    return <ErrorState message={friendlyMessage(query.error)} onRetry={() => void query.refetch()} />;
  }
  return <>{children(query.data)}</>;
}
