export type Role = "USER" | "ADMIN";

export interface Me {
  username: string;
  role: Role;
  display_name: string;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export type AuthStatus = "loading" | "authenticated" | "anonymous";
