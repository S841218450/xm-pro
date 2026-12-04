/** 会话存储：access token 与用户快照落 localStorage；refresh_token 由后端下发 httpOnly Cookie（前端不可读）。 */

import { storage } from "@/lib/storage";

export interface SessionUser {
  id: string;
  username: string;
  name: string;
  phone: string | null;
  role_id: string;
  role_code: string;
  role_name: string;
  permissions: string[];
  status: number;
}

const TOKEN_KEY = "orchard_admin_token";
const USER_KEY = "orchard_admin_user";

export function getToken(): string | null {
  return storage.get<string>(TOKEN_KEY);
}

export function getCachedUser(): SessionUser | null {
  return storage.get<SessionUser>(USER_KEY);
}

export function setSession(token: string, user: SessionUser): void {
  storage.set(TOKEN_KEY, token);
  storage.set(USER_KEY, user);
}

/** 仅续期 access token（refresh 后用户快照不变）。 */
export function setSessionToken(token: string): void {
  storage.set(TOKEN_KEY, token);
}

export function clearSession(): void {
  storage.remove(TOKEN_KEY);
  storage.remove(USER_KEY);
}

/** 权限判断："*" 为超管通配；perms 未加载时不拦截（接口侧仍会校验）。 */
export function hasPermission(perms: string[] | undefined, code: string): boolean {
  if (!perms) return true;
  return perms.includes("*") || perms.includes(code);
}