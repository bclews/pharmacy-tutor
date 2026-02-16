/** Thin wrapper around fetch that adds the Bearer token and handles 401 redirects. */

type ClearTokenFn = () => void;

let _clearToken: ClearTokenFn | null = null;

/** Called once from AuthProvider to register the token-clearing callback. */
export function registerClearToken(fn: ClearTokenFn) {
  _clearToken = fn;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiFetch<T>(
  url: string,
  token: string | null,
  options: RequestInit = {},
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(url, { ...options, headers });

  if (res.status === 401) {
    _clearToken?.();
    throw new ApiError(401, "Unauthorized");
  }

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const message =
      (body as Record<string, unknown>).detail ??
      (body as Record<string, unknown>).message ??
      res.statusText;
    throw new ApiError(res.status, String(message));
  }

  return res.json() as Promise<T>;
}
