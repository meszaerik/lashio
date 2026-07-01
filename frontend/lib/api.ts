export const API_BASE_URL =
  process.env.BACKEND_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://127.0.0.1:8000";

export function buildApiUrl(path: string): URL {
  return new URL(path, API_BASE_URL);
}
