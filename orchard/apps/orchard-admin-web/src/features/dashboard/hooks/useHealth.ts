import { useRequest } from "ahooks";

import { useArcoFeedback } from "@/components/arco-feedback";

import { fetchHealth } from "../services";

/** 服务状态轮询/刷新：loading 与 data 交由 useRequest 供给。 */
export function useHealth() {
  const { message } = useArcoFeedback();
  return useRequest(fetchHealth, {
    onError: (error: Error) => message.error?.(error.message),
  });
}
