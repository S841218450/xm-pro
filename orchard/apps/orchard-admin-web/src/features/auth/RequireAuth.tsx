import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";

import { getToken } from "@/lib/session";

/** 路由守卫：无 token 回登录页（带上原路径，登录后可回跳）。 */
export function RequireAuth({ children }: { children: ReactNode }) {
  const location = useLocation();
  if (!getToken()) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return children;
}