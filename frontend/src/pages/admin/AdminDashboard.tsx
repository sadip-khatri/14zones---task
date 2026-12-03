import { useState } from "react";
import { Link } from "react-router-dom";
import { BookingDetailModal } from "@/components/BookingDetailModal";
import { BookingRow } from "@/components/BookingCard";
import { Card, EmptyState, ErrorState, PageHeader, Spinner } from "@/components/ui";
import { useFetch } from "@/hooks/useFetch";
import { api } from "@/lib/api";
import { money, statusLabel } from "@/lib/format";
import { BOOKING_STATUSES } from "@/lib/types";

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <Card>
      <p className="text-xs font-medium text-slate-500 uppercase">{label}</p>
      <p className="mt-1 text-3xl font-bold">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </Card>
  );
}

export default function AdminDashboard() {
  const stats = useFetch(() => api.adminStats(), []);
  const pending = useFetch(() => api.adminBookings({ status: "PENDING", sort_by: "scheduled_at", order: "asc", page_size: 5 }), []);
  const [openId, setOpenId] = useState<number | null>(null);

  const s = stats.data;
  const maxCount = s ? Math.max(1, ...BOOKING_STATUSES.map((k) => s.by_status[k])) : 1;

  return (
    <>
      <PageHeader
        title="Admin dashboard"
        subtitle="Overview of your business."
        actions={
          <Link to="/admin/bookings" className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700">
            Manage bookings
          </Link>
        }
      />

      {stats.loading && <Spinner className="py-20" label="Loading dashboard…" />}
      {stats.error && <ErrorState error={stats.error} onRetry={stats.reload} />}

      {s && (
        <div className="space-y-8">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Stat label="Total bookings" value={s.total_bookings} hint={`${s.bookings_today} scheduled today (UTC)`} />
            <Stat label="Revenue (completed)" value={money(s.revenue_completed)} />
            <Stat label="Pipeline value" value={money(s.revenue_pipeline)} hint="Pending, confirmed, in progress" />
            <Stat label="Customers" value={s.total_customers} hint={`${s.active_services} active services`} />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <h2 className="mb-4 font-semibold">Bookings by status</h2>
              <ul className="space-y-3">
                {BOOKING_STATUSES.map((k) => (
                  <li key={k} className="text-sm">
                    <div className="mb-1 flex justify-between">
                      <span>{statusLabel(k)}</span>
                      <span className="font-medium">{s.by_status[k]}</span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100">
                      <div className="h-2 rounded-full bg-brand-500" style={{ width: `${(s.by_status[k] / maxCount) * 100}%` }} />
                    </div>
                  </li>
                ))}
              </ul>
            </Card>

            <div>
              <div className="mb-3 flex items-center justify-between">
                <h2 className="font-semibold">Awaiting confirmation</h2>
                <Link to="/admin/bookings" className="text-sm font-medium text-brand-600 hover:underline">
                  View all
                </Link>
              </div>
              {pending.loading && <Spinner className="py-8" />}
              {pending.error && <ErrorState error={pending.error} onRetry={pending.reload} />}
              {pending.data && pending.data.items.length === 0 && <EmptyState title="All caught up" message="No pending bookings." />}
              <div className="space-y-2">
                {pending.data?.items.map((b) => (
                  <BookingRow key={b.id} booking={b} onClick={() => setOpenId(b.id)} />
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {openId !== null && <BookingDetailModal bookingId={openId} showCustomer onClose={() => setOpenId(null)} />}
    </>
  );
}
