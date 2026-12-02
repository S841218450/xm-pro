/** 会话存储：JWT 与用户快照落 localStorage；刷新页面保持登录态。 */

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
  return localStorage.getItem(TOKEN_KEY);
}

export function getCachedUser(): SessionUser | null {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as SessionUser;
  } catch {
    return null;
  }
}

export function setSession(token: string, user: SessionUser): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

/** 权限判断："*" 为超管通配；perms 未加载时不拦截（接口侧仍会校验）。 */
export function hasPermission(perms: string[] | undefined, code: string): boolean {
  if (!perms) return true;
  return perms.includes("*") || perms.includes(code);
}