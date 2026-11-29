import type { LoginRequest, Me } from "../types/auth";
import { request } from "./http";

export function login(credentials: LoginRequest): Promise<Me> {
  return request<Me>("POST", "/auth/login", credentials);
}

export function logout(): Promise<void> {
  return request<void>("POST", "/auth/logout");
}

export function getMe(signal?: AbortSignal): Promise<Me> {
  return request<Me>("GET", "/auth/me", undefined, signal);
}
