export type ApiErrorCode =
  | "NETWORK"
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
      return "Cannot reach the QA Agent API. Is the backend running on :8000? (Or enable mock mode.)";
    }
    if (error.code === "NOT_FOUND") return "Not found.";
    if (error.code === "SERVER") return "The QA Agent API returned a server error.";
    return error.message;
  }
  return error instanceof Error ? error.message : "Something went wrong.";
}
