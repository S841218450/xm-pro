import { clearSession, getToken, setSessionToken } from "@/lib/session";
import { toast } from "@/lib/toast";

// 生产：nginx 剥 /orchard 前缀后转发到 api 的 /api；开发：vite 代理 /api → 8000
const API_BASE =
  import.meta.env.VITE_API_BASE ??
  (import.meta.env.PROD ? "/orchard/api" : "/api");
/** 单请求超时：后端接口 P95 目标 500ms，15s 足够覆盖冷启动与采集详情查询。 */
const DEFAULT_TIMEOUT_MS = 15_000;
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

/** 在飞行中的 GET：同 method+path+token 共享一次请求，避免重复打点。 */
const inFlightGets = new Map<string, Promise<unknown>>();

/** 合并多个 AbortSignal：任一触发即中止（超时、调用方取消、页面卸载）。 */
function mergeSignals(...signals: (AbortSignal | null | undefined)[]): AbortSignal | undefined {
  const valid = signals.filter((signal): signal is AbortSignal => Boolean(signal));
  if (valid.length === 0) return undefined;
  if (valid.length === 1) return valid[0];
  if (typeof AbortSignal.any === "function") return AbortSignal.any(valid);
  const controller = new AbortController();
  valid.forEach((signal) => {
    if (signal.aborted) controller.abort();
    else signal.addEventListener("abort", () => controller.abort(), { once: true });
  });
  return controller.signal;
}

/** 写操作自动带幂等键：双击/重试不会产生两条业务记录（后端按 key 去重回放）。 */
function idempotencyKey(init: RequestInit | undefined): string | undefined {
  if (!init?.method || init.method.toUpperCase() === "GET") return undefined;
  const headers = new Headers(init.headers ?? {});
  const existing = headers.get("Idempotency-Key");
  if (existing) return existing;
  const generated = crypto.randomUUID();
  headers.set("Idempotency-Key", generated);
  init.headers = headers;
  return generated;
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
  window.location.assign(`${import.meta.env.BASE_URL}login`);
}

/** 统一请求入口：解包信封，业务错误抛 BizError，网络错误统一 toast。 */
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isGet = !init?.method || init.method.toUpperCase() === "GET";
  const dedupeKey = isGet ? `GET ${path} ${getToken() ?? ""}` : null;
  if (dedupeKey) {
    const shared = inFlightGets.get(dedupeKey) as Promise<T> | undefined;
    if (shared) return shared;
  }
  const task = runRequest<T>(path, init);
  if (dedupeKey) {
    inFlightGets.set(dedupeKey, task);
    void task.finally(() => inFlightGets.delete(dedupeKey)).catch(() => undefined);
  }
  return task;
}

async function runRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const isAuthPath = AUTH_PATHS.some((p) => path.startsWith(p));
  idempotencyKey(init);
  let timedOut = false;

  /** 单次尝试：独立超时 + 调用方取消合并（重试也重新计时，不会裸奔）。 */
  const attempt = async (token: string | null): Promise<Response> => {
    const timeoutController = new AbortController();
    const timer = setTimeout(() => {
      timedOut = true;
      timeoutController.abort();
    }, DEFAULT_TIMEOUT_MS);
    try {
      return await fetch(`${API_BASE}${path}`, {
        credentials: "same-origin",
        ...init,
        signal: mergeSignals(timeoutController.signal, init?.signal),
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          ...init?.headers,
        },
      });
    } finally {
      clearTimeout(timer);
    }
  };

  let response: Response;
  try {
    response = await attempt(getToken());
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw timedOut ? new NetworkError("请求超时，请稍后重试") : new NetworkError("请求已取消");
    }
    toast.error("网络异常，请稍后重试");
    throw new NetworkError();
  }

  // access token 过期：用 refresh_token 静默续期后重放一次原请求
  if (response.status === 401 && !isAuthPath) {
    try {
      const token = await refreshAccessToken();
      response = await attempt(token);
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

export const get = <T>(path: string, init?: RequestInit): Promise<T> => request<T>(path, init);

export const post = <T>(path: string, body?: unknown): Promise<T> =>
  request<T>(path, { method: "POST", body: JSON.stringify(body ?? {}) });

export const put = <T>(path: string, body?: unknown): Promise<T> =>
  request<T>(path, { method: "PUT", body: JSON.stringify(body ?? {}) });

export const del = <T>(path: string): Promise<T> => request<T>(path, { method: "DELETE" });
