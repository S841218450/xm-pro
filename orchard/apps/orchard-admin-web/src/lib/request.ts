import { clearSession, getToken, setSessionToken } from "@/lib/session";
import { toast } from "@/lib/toast";

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";
const REFRESH_PATH = "/admin/auth/refresh";
/** 认证流程接口自身 401 时不做续期重试。 */
const AUTH_PATHS = ["/admin/auth/login", REFRESH_PATH];

export interface EnvelopeBody<T> {
  success: boolean;
  code: number;
  data: T | null;
  msg: string;
}

/** 业务错误：信封 success=false（HTTP 状态通常仍为 200）。 */
export class BizError extends Error {
  readonly code: number;

  constructor(code: number, message: string) {
    super(message);
    this.name = "BizError";
    this.code = code;
  }
}

/** 网络层错误：请求未送达或响应非 JSON。 */
export class NetworkError extends Error {
  constructor(message = "网络异常，请稍后重试") {
    super(message);
    this.name = "NetworkError";
  }
}

async function parseEnvelope<T>(response: Response): Promise<T> {
  const body = (await response.json().catch(() => null)) as EnvelopeBody<T> | null;
  if (!body || typeof body.success !== "boolean") {
    throw new NetworkError("服务响应异常，请稍后重试");
  }
  if (!body.success) {
    throw new BizError(body.code, body.msg);
  }
  // 断言原因：后端约定 success=true 时 data 必有值；null 收窄为 T
  return body.data as T;
}

interface RefreshData {
  access_token: string;
}

let refreshPromise: Promise<string> | null = null;
let redirecting = false;

/** 用 httpOnly Cookie 中的 refresh_token 静默换新 access token；并发请求共享同一次刷新。 */
function refreshAccessToken(): Promise<string> {
  refreshPromise ??= (async () => {
    const response = await fetch(`${API_BASE}${REFRESH_PATH}`, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
    });
    const body = (await response.json().catch(() => null)) as EnvelopeBody<RefreshData> | null;
    if (!body?.success || !body.data?.access_token) {
      throw new Error("会话已过期");
    }
    setSessionToken(body.data.access_token);
    return body.data.access_token;
  })();
  return refreshPromise.finally(() => {
    refreshPromise = null;
  });
}

/** 续期失败：清本地会话并回登录页（防并发重复跳转）。 */
function redirectToLogin(): void {
  if (redirecting) return;
  redirecting = true;
  clearSession();
  toast.warning("登录已过期，请重新登录");
  window.location.assign("/login");
}

/** 统一请求入口：解包信封，业务错误抛 BizError，网络错误统一 toast。 */
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isAuthPath = AUTH_PATHS.some((p) => path.startsWith(p));
  const doFetch = (token: string | null): Promise<Response> => {
    return fetch(`${API_BASE}${path}`, {
      credentials: "same-origin",
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...init?.headers,
      },
    });
  };

  let response: Response;
  try {
    response = await doFetch(getToken());
  } catch {
    toast.error("网络异常，请稍后重试");
    throw new NetworkError();
  }

  // access token 过期：用 refresh_token 静默续期后重放一次原请求
  if (response.status === 401 && !isAuthPath) {
    try {
      const token = await refreshAccessToken();
      response = await doFetch(token);
    } catch {
      redirectToLogin();
      throw new BizError(401, "未登录");
    }
  }

  if (response.status === 401) {
    if (isAuthPath) {
      // 登录/刷新接口自身 401：不跳转，交由调用方提示
      throw new BizError(401, "账号或密码错误");
    }
    redirectToLogin();
    throw new BizError(401, "未登录");
  }

  try {
    return await parseEnvelope<T>(response);
  } catch (error) {
    if (error instanceof NetworkError) {
      toast.error(error.message);
    }
    throw error;
  }
}

export const get = <T>(path: string): Promise<T> => request<T>(path);

export const post = <T>(path: string, body?: unknown): Promise<T> =>
  request<T>(path, { method: "POST", body: JSON.stringify(body ?? {}) });

export const put = <T>(path: string, body?: unknown): Promise<T> =>
  request<T>(path, { method: "PUT", body: JSON.stringify(body ?? {}) });

export const del = <T>(path: string): Promise<T> => request<T>(path, { method: "DELETE" });
