import { QueryClient, isServer } from "@tanstack/react-query";

import { ApiError } from "@/lib/api/ApiError";

// Retrying cannot fix these: a missing or wrong key, a run that does not exist, a request the server rejected.
const NO_RETRY = new Set(["UNAUTHORIZED", "NOT_FOUND", "BAD_REQUEST"]);

function makeQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 10_000,
        gcTime: 5 * 60_000,
        retry: (failureCount, error) => !(error instanceof ApiError && NO_RETRY.has(error.code)) && failureCount < 2,
        refetchOnWindowFocus: false,
      },
    },
  });
}

let browserQueryClient: QueryClient | undefined;

/** One client on the browser; a fresh one per request on the server. */
export function getQueryClient(): QueryClient {
  if (isServer) return makeQueryClient();
  if (!browserQueryClient) browserQueryClient = makeQueryClient();
  return browserQueryClient;
}
