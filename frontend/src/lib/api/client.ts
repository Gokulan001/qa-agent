import { getUseMocks } from "@/config/dataSource";
import { env } from "@/config/env";
import { mockRequest } from "@/lib/mocks";

import { ApiError, type ApiErrorCode } from "./ApiError";

/** The single network boundary. Mock-mode short-circuits here — no component knows. */
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (getUseMocks()) {
    return mockRequest<T>(path, init);
  }

  const url = `${env.apiBaseUrl}${path}`;

  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(0, "NETWORK", "Network request failed.", url);
  }

  if (!res.ok) {
    const code: ApiErrorCode =
      res.status === 404
        ? "NOT_FOUND"
        : res.status >= 500
          ? "SERVER"
          : res.status === 400 || res.status === 422
            ? "BAD_REQUEST"
            : "UNKNOWN";
    throw new ApiError(res.status, code, `Request failed (${res.status}).`, url);
  }

  return (await res.json()) as T;
}
