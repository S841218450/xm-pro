/** 统一请求入口（PC 装配层）：传输核心在 @orchard/shared/request，此处只注入平台差异。 */

import { createRequest } from "@orchard/shared/request";

import { clearSession, getToken, setSessionToken } from "@/lib/session";
import { toast } from "@/lib/toast";

// 生产：nginx 剥 /orchard 前缀后转发到 api 的 /api；开发：vite 代理 /api → 8000
const API_BASE =
  import.meta.env.VITE_API_BASE ??
  (import.meta.env.PROD ? "/orchard/api" : "/api");

const client = createRequest({
  apiBase: API_BASE,
  getToken,
  setToken: setSessionToken,
  clearSession,
  // 会话已由核心清理；这里负责提示与跳登录
  onSessionExpired: () => {
    toast.warning("登录已过期，请重新登录");
    window.location.assign(`${import.meta.env.BASE_URL}login`);
  },
  onNetworkError: (message) => toast.error(message),
});

export const request = client.request;
export const get = client.get;
export const post = client.post;
export const put = client.put;
export const del = client.del;

export {
  BizError,
  NetworkError,
  type EnvelopeBody,
  type RequestPlatform,
} from "@orchard/shared/request";
