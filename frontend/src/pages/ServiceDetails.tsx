import { Link, useNavigate, useParams } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { Alert, Badge, Button, Card, ErrorState, Spinner } from "@/components/ui";
import { useFetch } from "@/hooks/useFetch";
import { api } from "@/lib/api";
import { duration, money } from "@/lib/format";

export default function ServiceDetails() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const { data: s, loading, error, reload } = useFetch(() => api.getService(id!), [id]);

  if (loading) return <Spinner className="py-24" label="Loading service…" />;
  if (error?.status === 404)
    return (
      <div className="py-16 text-center">
        <h1 className="text-xl font-semibold">Service not found</h1>
        <p className="mt-1 text-slate-600">It may have been removed or is no longer offered.</p>
        <Link to="/services" className="mt-4 inline-block font-medium text-brand-600 hover:underline">
          ← Back to services
        </Link>
      </div>
    );
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!s) return null;

  const bookable = s.is_active && s.is_available;
  const bookPath = `/services/${s.id}/book`;

  return (
    <div className="mx-auto max-w-3xl">
      <Link to="/services" className="text-sm text-slate-500 hover:text-slate-800">
        ← All services
      </Link>
      <Card className="mt-3">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <Badge tone="brand">{s.category}</Badge>
          {!s.is_active && <Badge tone="red">Deactivated</Badge>}
          {s.is_active && !s.is_available && <Badge tone="amber">Temporarily unavailable</Badge>}
        </div>
        <h1 className="text-3xl font-bold tracking-tight">{s.name}</h1>
        <p className="mt-4 whitespace-pre-wrap text-slate-700">{s.description || "No description provided."}</p>

        <dl className="mt-6 grid grid-cols-2 gap-4 border-t border-slate-100 pt-5 sm:grid-cols-3">
          <div>
            <dt className="text-xs font-medium text-slate-500 uppercase">Price</dt>
            <dd className="mt-1 text-2xl font-bold">{money(s.price)}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-slate-500 uppercase">Duration</dt>
            <dd className="mt-1 text-2xl font-bold">{duration(s.duration_minutes)}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-slate-500 uppercase">Spots per time slot</dt>
            <dd className="mt-1 text-2xl font-bold">{s.max_bookings_per_slot}</dd>
          </div>
        </dl>

        <div className="mt-6">
          {!bookable ? (
            <Alert tone="info">This service can't be booked right now. Please check back later.</Alert>
          ) : user?.role === "ADMIN" ? (
            <Alert tone="info">You're signed in as an administrator. Only customers can create bookings.</Alert>
          ) : user ? (
            <Button onClick={() => navigate(bookPath)}>Book this service</Button>
          ) : (
            <div className="flex flex-wrap items-center gap-3">
              <Button onClick={() => navigate("/login", { state: { from: bookPath } })}>Log in to book</Button>
              <span className="text-sm text-slate-500">
                or{" "}
                <Link to="/register" className="font-medium text-brand-600 hover:underline">
                  create an account
                </Link>
              </span>
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}
