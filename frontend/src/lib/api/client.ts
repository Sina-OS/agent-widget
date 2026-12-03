const CSRF_COOKIE = "widget_csrf";
const CSRF_HEADER = "X-CSRF-Token";

export class ApiError extends Error {
  status: number;
  detail: string;
  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

function leerCookie(nombre: string): string | null {
  const match = document.cookie.match(
    new RegExp("(?:^|; )" + nombre + "=([^;]*)"),
  );
  return match ? decodeURIComponent(match[1]) : null;
}

export function csrfHeader(): Record<string, string> {
  const csrf = leerCookie(CSRF_COOKIE);
  return csrf ? { [CSRF_HEADER]: csrf } : {};
}

export const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";
