import { get, post } from "@/lib/request";

import type { LoginPayload, TokenResponse, UserProfile } from "./types";

export function login(payload: LoginPayload): Promise<TokenResponse> {
  return post<TokenResponse>("/admin/auth/login", payload);
}

export function fetchMe(): Promise<UserProfile> {
  return get<UserProfile>("/admin/auth/me");
}

export function logout(): Promise<null> {
  return post<null>("/admin/auth/logout");
}