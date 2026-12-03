import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { BookingRow } from "@/components/BookingCard";
import { BookingDetailModal } from "@/components/BookingDetailModal";
import { Card, EmptyState, ErrorState, PageHeader, Spinner } from "@/components/ui";
import { useFetch } from "@/hooks/useFetch";
import { api } from "@/lib/api";
import { statusLabel } from "@/lib/format";
import { BOOKING_STATUSES } from "@/lib/types";

export default function CustomerDashboard() {
  const { user } = useAuth();
  const { data, loading, error, reload } = useFetch(() => api.mySummary(), []);
  const [openId, setOpenId] = useState<number | null>(null);

  return (
    <>
      <PageHeader
        title={`Hello, ${user?.full_name.split(" ")[0]} 👋`}
        subtitle="Here's what's happening with your bookings."
        actions={
          <Link to="/services" className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700">
            Book a service
          </Link>
        }
      />

      {loading && <Spinner className="py-20" label="Loading your dashboard…" />}
      {error && <ErrorState error={error} onRetry={reload} />}

      {data && (
        <div className="space-y-8">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
            <Card className="col-span-2 lg:col-span-1">
              <p className="text-xs font-medium text-slate-500 uppercase">Total</p>
              <p className="mt-1 text-3xl font-bold">{data.total}</p>
            </Card>
            {BOOKING_STATUSES.map((s) => (
              <Card key={s}>
                <p className="text-xs font-medium text-slate-500 uppercase">{statusLabel(s)}</p>
                <p className="mt-1 text-3xl font-bold">{data.by_status[s]}</p>
              </Card>
            ))}
          </div>

          <section>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-semibold">Upcoming bookings</h2>
              <Link to="/bookings" className="text-sm font-medium text-brand-600 hover:underline">
                View all
              </Link>
            </div>
            {data.upcoming.length === 0 ? (
              <EmptyState
                title="Nothing scheduled yet"
                message="Browse our services and pick a time that works for you."
                action={
                  <Link to="/services" className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700">
                    Browse services
                  </Link>
                }
              />
            ) : (
              <div className="space-y-2">
                {data.upcoming.map((b) => (
                  <BookingRow key={b.id} booking={b} onClick={() => setOpenId(b.id)} />
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      {openId !== null && <BookingDetailModal bookingId={openId} onClose={() => setOpenId(null)} />}
    </>
  );
}
