export const CLIENT_API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8010";

export function buildClientApiUrl(path: string): string {
  return new URL(path, CLIENT_API_BASE_URL).toString();
}
