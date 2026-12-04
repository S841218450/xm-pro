import type { SessionUser } from "@/lib/session";

/** 员工视图与登录入参（对应后端 auth.schemas）。 */
export type UserProfile = SessionUser;

export interface LoginPayload {
  username: string;
  password: string;
}

/** 登录/刷新响应：refresh_token 经 httpOnly Set-Cookie 下发，不在响应体中。 */
export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}