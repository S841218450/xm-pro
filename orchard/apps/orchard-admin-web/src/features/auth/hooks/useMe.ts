import { useRequest } from "ahooks";

import { getToken } from "@/lib/session";

import { fetchMe } from "../services";

/** 当前登录员工：有 token 才请求；401 由 request 层统一跳登录。 */
export function useMe() {
  return useRequest(fetchMe, { ready: getToken() !== null });
}