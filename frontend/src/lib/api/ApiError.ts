export type ApiErrorCode =
  | "NETWORK"
  | "UNAUTHORIZED"
  | "NOT_FOUND"
  | "SERVER"
  | "BAD_REQUEST"
  | "UNKNOWN";

export class ApiError extends Error {
  readonly status: number;
  readonly code: ApiErrorCode;
  readonly url: string;

  constructor(status: number, code: ApiErrorCode, message: string, url: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.url = url;
  }
}

export function friendlyMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "NETWORK") {
      return "Cannot reach the QA Agent API. It may be switched off, or not running yet. Switch to Mock data, or start the backend.";
    }
    if (error.code === "UNAUTHORIZED") {
      return "The QA Agent API needs an API key. Click the key icon in the top bar and enter it.";
    }
    if (error.code === "NOT_FOUND") return "Not found.";
    if (error.code === "SERVER") return "The QA Agent API returned a server error.";
    return error.message;
  }
  return error instanceof Error ? error.message : "Something went wrong.";
}
