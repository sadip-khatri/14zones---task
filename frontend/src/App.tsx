import { lazy, Suspense } from "react";
import { Link, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { GuestOnly, homeFor, ProtectedRoute } from "@/auth/ProtectedRoute";
import { Layout } from "@/components/Layout";
import { Spinner } from "@/components/ui";

import Login from "@/pages/Login";
import Register from "@/pages/Register";
import CustomerDashboard from "@/pages/CustomerDashboard";
import ServiceList from "@/pages/ServiceList";
import ServiceDetails from "@/pages/ServiceDetails";
import BookingCreate from "@/pages/BookingCreate";
import MyBookings from "@/pages/MyBookings";

// Admin screens are only needed by admins, so keep them out of the customer bundle.
const AdminDashboard = lazy(() => import("@/pages/admin/AdminDashboard"));
const AdminServices = lazy(() => import("@/pages/admin/AdminServices"));
const AdminBookings = lazy(() => import("@/pages/admin/AdminBookings"));
const AdminUsers = lazy(() => import("@/pages/admin/AdminUsers"));

function Home() {
  const { user, initializing } = useAuth();
  if (initializing) return <Spinner className="py-32" />;
  return <Navigate to={user ? homeFor(user.role) : "/services"} replace />;
}

function NotFound() {
  return (
    <div className="py-24 text-center">
      <p className="text-5xl font-bold text-slate-300">404</p>
      <p className="mt-2 text-lg font-semibold">Page not found</p>
      <Link to="/" className="mt-4 inline-block font-medium text-brand-600 hover:underline">
        Go home
      </Link>
    </div>
  );
}

export default function App() {
  return (
    <Suspense fallback={<Spinner className="py-32" />}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Home />} />

          {/* Public catalogue */}
          <Route path="services" element={<ServiceList />} />
          <Route path="services/:id" element={<ServiceDetails />} />

          <Route element={<GuestOnly />}>
            <Route path="login" element={<Login />} />
            <Route path="register" element={<Register />} />
          </Route>

          {/* Customer area */}
          <Route element={<ProtectedRoute role="CUSTOMER" />}>
            <Route path="dashboard" element={<CustomerDashboard />} />
            <Route path="services/:id/book" element={<BookingCreate />} />
            <Route path="bookings" element={<MyBookings />} />
          </Route>

          {/* Admin area */}
          <Route path="admin" element={<ProtectedRoute role="ADMIN" />}>
            <Route index element={<AdminDashboard />} />
            <Route path="services" element={<AdminServices />} />
            <Route path="bookings" element={<AdminBookings />} />
            <Route path="users" element={<AdminUsers />} />
          </Route>

          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
