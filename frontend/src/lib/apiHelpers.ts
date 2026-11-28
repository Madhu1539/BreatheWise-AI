export function resolveApiBase(rawUrl?: string): string {
  const raw = (rawUrl || "http://localhost:8000/api/v1").trim().replace(/\/+$/, "");
  return raw.endsWith("/api/v1") ? raw : `${raw}/api/v1`;
}

export function getErrorMessage(err: unknown, fallback: string): string {
  return err instanceof Error && err.message ? err.message : fallback;
}

export type ApiErrorPayload = {
  detail?: string | Array<{ msg?: string; message?: string }> | { message?: string };
};

export function parseApiErrorDetail(payload: ApiErrorPayload, status: number): string {
  if (typeof payload.detail === "string") {
    return payload.detail;
  }
  if (Array.isArray(payload.detail)) {
    return payload.detail
      .map((d) => d.msg?.replace(/^Value error,\s*/i, "") || d.message || JSON.stringify(d))
      .join(". ");
  }
  if (payload.detail && typeof payload.detail === "object") {
    return payload.detail.message || JSON.stringify(payload.detail);
  }
  return `HTTP ${status}`;
}
