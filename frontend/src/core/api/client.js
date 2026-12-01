import { useAuthStore } from "../auth/useAuthStore";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export class ApiError extends Error {
  constructor(message, status, code, requestId) {
    super(message);
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

let refreshPromise = null;

async function attemptRefresh() {
  if (!refreshPromise) {
    refreshPromise = fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    })
      .then(async (res) => {
        if (!res.ok) {
          useAuthStore.getState().clearSession();
          return null;
        }
        const data = await res.json();
        useAuthStore.getState().setSession({
          accessToken: data.access_token,
          user: data.user,
          organization: data.organization,
          permissions: data.permissions,
        });
        return data.access_token;
      })
      .catch(() => {
        useAuthStore.getState().clearSession();
        return null;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

export async function apiRequest(path, options = {}) {
  const { method = "GET", body, headers = {}, retry = true, rawResponse = false } = options;
  const token = useAuthStore.getState().accessToken;

  const finalHeaders = { ...headers };
  if (!(body instanceof FormData) && body !== undefined && !finalHeaders["Content-Type"]) {
    finalHeaders["Content-Type"] = "application/json";
  }
  if (token) {
    finalHeaders["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    credentials: "include",
    headers: finalHeaders,
    body: body instanceof FormData ? body : body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (res.status === 401 && retry && !path.startsWith("/auth/login")) {
    const newToken = await attemptRefresh();
    if (newToken) {
      return apiRequest(path, { ...options, retry: false });
    }
  }

  if (!res.ok) {
    let errBody = {};
    try {
      errBody = await res.json();
    } catch {
      // ignore
    }
    const err = errBody.error || {};
    throw new ApiError(
      err.message || `Request failed with status ${res.status}`,
      res.status,
      err.code || "API_ERROR",
      err.request_id
    );
  }

  if (rawResponse) return res;
  if (res.status === 204) return null;
  return res.json();
}

export { attemptRefresh };
