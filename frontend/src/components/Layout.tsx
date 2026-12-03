import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { Button } from "./ui";

interface NavItem {
  to: string;
  label: string;
  end?: boolean;
}

const CUSTOMER_LINKS: NavItem[] = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/services", label: "Services" },
  { to: "/bookings", label: "My bookings" },
];
const ADMIN_LINKS: NavItem[] = [
  { to: "/admin", label: "Dashboard", end: true },
  { to: "/admin/services", label: "Services" },
  { to: "/admin/bookings", label: "Bookings" },
  { to: "/admin/users", label: "Users" },
];

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  const links: NavItem[] = user?.role === "ADMIN" ? ADMIN_LINKS : user ? CUSTOMER_LINKS : [{ to: "/services", label: "Services" }];
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `rounded-md px-3 py-2 text-sm font-medium ${isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100"}`;

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <Link to="/" className="flex items-center gap-2 text-lg font-bold text-brand-700">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-600 text-white">B</span>
            BookIt
          </Link>

          <button className="rounded p-2 text-slate-600 hover:bg-slate-100 md:hidden" aria-label="Toggle menu" onClick={() => setOpen((o) => !o)}>
            ☰
          </button>

          <nav className="hidden items-center gap-1 md:flex" aria-label="Main">
            {links.map((l) => (
              <NavLink key={l.to} to={l.to} end={l.end} className={linkClass}>
                {l.label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden items-center gap-3 md:flex">
            {user ? (
              <>
                <div className="text-right leading-tight">
                  <p className="text-sm font-medium">{user.full_name}</p>
                  <p className="text-xs text-slate-500">{user.role === "ADMIN" ? "Administrator" : "Customer"}</p>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    logout();
                    navigate("/login");
                  }}
                >
                  Log out
                </Button>
              </>
            ) : (
              <>
                <Link to="/login" className="text-sm font-medium text-slate-600 hover:text-slate-900">
                  Log in
                </Link>
                <Link to="/register" className="rounded-lg bg-brand-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-brand-700">
                  Sign up
                </Link>
              </>
            )}
          </div>
        </div>

        {open && (
          <div className="border-t border-slate-200 px-4 py-3 md:hidden">
            <nav className="flex flex-col gap-1" aria-label="Mobile">
              {links.map((l) => (
                <NavLink key={l.to} to={l.to} end={l.end} className={linkClass} onClick={() => setOpen(false)}>
                  {l.label}
                </NavLink>
              ))}
              {user ? (
                <button
                  className="rounded-md px-3 py-2 text-left text-sm font-medium text-red-600 hover:bg-red-50"
                  onClick={() => {
                    logout();
                    setOpen(false);
                    navigate("/login");
                  }}
                >
                  Log out ({user.full_name})
                </button>
              ) : (
                <>
                  <NavLink to="/login" className={linkClass} onClick={() => setOpen(false)}>
                    Log in
                  </NavLink>
                  <NavLink to="/register" className={linkClass} onClick={() => setOpen(false)}>
                    Sign up
                  </NavLink>
                </>
              )}
            </nav>
          </div>
        )}
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 py-4 text-center text-xs text-slate-500">
        BookIt · Service Booking &amp; Order Management demo
      </footer>
    </div>
  );
}
