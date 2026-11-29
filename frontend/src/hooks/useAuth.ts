import { useContext } from "react";
import { AuthContext } from "../features/auth/AuthProvider";
import type { AuthContextValue } from "../features/auth/AuthProvider";

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth musí byť použité vnútri AuthProvider.");
  return ctx;
}
