import { useNavigate } from "react-router";

import { useArcoFeedback } from "@/components/arco-feedback";
import { clearSession } from "@/lib/session";

import { logout } from "../services";

/** 登出并回登录页：接口失败不阻塞本地清理（JWT 无状态）。 */
export function useLogout() {
  const navigate = useNavigate();
  const { message } = useArcoFeedback();

  return async () => {
    try {
      await logout();
    } catch {
      // 登出失败不阻塞本地清理（JWT 无状态）
    } finally {
      clearSession();
      message.success?.("已登出");
      navigate("/login", { replace: true });
    }
  };
}
