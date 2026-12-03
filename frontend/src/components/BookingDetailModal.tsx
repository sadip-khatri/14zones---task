import { api } from "@/lib/api";
import { dateTime, money, statusLabel } from "@/lib/format";
import { useFetch } from "@/hooks/useFetch";
import { ErrorState, Modal, Spinner, StatusBadge } from "./ui";

export function BookingDetailModal({ bookingId, onClose, showCustomer }: { bookingId: number; onClose: () => void; showCustomer?: boolean }) {
  const { data: b, loading, error, reload } = useFetch(() => api.getBooking(bookingId), [bookingId]);

  return (
    <Modal title={`Booking #${bookingId}`} onClose={onClose}>
      {loading && <Spinner className="py-10" />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {b && (
        <div className="space-y-5 text-sm">
          <div className="flex items-center justify-between">
            <p className="text-base font-semibold">{b.service.name}</p>
            <StatusBadge status={b.status} />
          </div>
          <dl className="grid grid-cols-3 gap-x-4 gap-y-2">
            <dt className="text-slate-500">When</dt>
            <dd className="col-span-2">{dateTime(b.scheduled_at)}</dd>
            {showCustomer && (
              <>
                <dt className="text-slate-500">Customer</dt>
                <dd className="col-span-2">
                  {b.customer.full_name} <span className="text-slate-500">({b.customer.email})</span>
                </dd>
              </>
            )}
            <dt className="text-slate-500">Price</dt>
            <dd className="col-span-2 font-medium">{money(b.total_price)}</dd>
            <dt className="text-slate-500">Phone</dt>
            <dd className="col-span-2">{b.contact_phone}</dd>
            <dt className="text-slate-500">Address</dt>
            <dd className="col-span-2">{b.address ?? "—"}</dd>
            <dt className="text-slate-500">Notes</dt>
            <dd className="col-span-2 whitespace-pre-wrap">{b.notes ?? "—"}</dd>
          </dl>

          <div>
            <p className="mb-2 font-semibold">History</p>
            <ol className="space-y-2 border-l-2 border-slate-200 pl-4">
              {(b.history ?? []).map((h) => (
                <li key={h.id}>
                  <p className="font-medium">
                    {h.from_status ? `${statusLabel(h.from_status)} → ` : "Created as "}
                    {statusLabel(h.to_status)}
                  </p>
                  <p className="text-xs text-slate-500">
                    {dateTime(h.created_at)}
                    {h.note ? ` · ${h.note}` : ""}
                  </p>
                </li>
              ))}
            </ol>
          </div>
        </div>
      )}
    </Modal>
  );
}
