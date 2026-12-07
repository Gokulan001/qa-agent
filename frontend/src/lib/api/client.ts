import { getApiKey } from "@/config/apiKey";
import { getUseMocks } from "@/config/dataSource";
import { env } from "@/config/env";
import { mockRequest } from "@/lib/mocks";

import { ApiError, type ApiErrorCode } from "./ApiError";

function errorCode(status: number): ApiErrorCode {
  if (status === 401 || status === 403) return "UNAUTHORIZED";
  if (status === 404) return "NOT_FOUND";
  if (status >= 500) return "SERVER";
  if (status === 400 || status === 422) return "BAD_REQUEST";
  return "UNKNOWN";
}

/** Fetch from the backend with the API key attached. Throws ApiError for a network failure or a non-2xx answer.
 *  The key travels in a header, never in the URL, so it stays out of server logs and browser history. */
export async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  const url = `${env.apiBaseUrl}${path}`;
  const key = getApiKey();

  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      headers: {
        // ngrok's free plan answers browser API calls with a warning page unless this header is sent. Other hosts ignore it.
        "ngrok-skip-browser-warning": "1",
        ...(key ? { "X-API-Key": key } : {}),
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(0, "NETWORK", "Network request failed.", url);
  }

  if (!res.ok) {
    throw new ApiError(res.status, errorCode(res.status), `Request failed (${res.status}).`, url);
  }
  return res;
}

/** The single JSON boundary. Mock-mode short-circuits here — no component knows. */
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (getUseMocks()) {
    return mockRequest<T>(path, init);
  }

  const res = await apiFetch(path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  return (await res.json()) as T;
}
