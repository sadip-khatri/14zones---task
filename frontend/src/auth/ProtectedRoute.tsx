import { Navigate, Outlet, useLocation } from "react-router-dom";
import { Spinner } from "@/components/ui";
import type { Role } from "@/lib/types";
import { useAuth } from "./AuthContext";

export const homeFor = (role: Role) => (role === "ADMIN" ? "/admin" : "/dashboard");

/** Gate for a group of routes. Anonymous users go to /login; wrong-role users go to their own home. */
export function ProtectedRoute({ role }: { role?: Role }) {
  const { user, initializing } = useAuth();
  const location = useLocation();

  if (initializing) return <Spinner className="py-32" label="Loading your session…" />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (role && user.role !== role) return <Navigate to={homeFor(user.role)} replace />;
  return <Outlet />;
}

/** Login/register pages bounce signed-in users to their dashboard. */
export function GuestOnly() {
  const { user, initializing } = useAuth();
  if (initializing) return <Spinner className="py-32" />;
  if (user) return <Navigate to={homeFor(user.role)} replace />;
  return <Outlet />;
}
