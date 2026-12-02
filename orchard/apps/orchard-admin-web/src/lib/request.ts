import { getToken } from "@/lib/session";
import { toast } from "@/lib/toast";

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";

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

/** 统一请求入口：解包信封，业务错误抛 BizError，网络错误统一 toast。 */
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  const token = getToken();
  try {
    response = await fetch(`${API_BASE}${path}`, {
      credentials: "same-origin",
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...init?.headers,
      },
    });
  } catch {
    toast.error("网络异常，请稍后重试");
    throw new NetworkError();
  }

  if (response.status === 401) {
    toast.warning("登录已过期，请重新登录");
    window.location.assign("/login");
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
