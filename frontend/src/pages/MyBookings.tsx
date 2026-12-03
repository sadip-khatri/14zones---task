import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BookingDetailModal } from "@/components/BookingDetailModal";
import { useToast } from "@/components/Toast";
import { Button, EmptyState, ErrorState, Modal, PageHeader, Pagination, Select, Spinner, StatusBadge, TableWrap, Td, Textarea, Th } from "@/components/ui";
import { useFetch } from "@/hooks/useFetch";
import { ApiError, api } from "@/lib/api";
import { dateTime, money, statusLabel } from "@/lib/format";
import { BOOKING_STATUSES, type Booking, type BookingStatus } from "@/lib/types";

export default function MyBookings() {
  const toast = useToast();
  const [status, setStatus] = useState<BookingStatus | "">("");
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState<number | null>(null);
  const [cancelTarget, setCancelTarget] = useState<Booking | null>(null);
  const [reason, setReason] = useState("");
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => setPage(1), [status]);
  const { data, loading, error, reload } = useFetch(
    () => api.myBookings({ status: status || undefined, page, page_size: 8, sort_by: "scheduled_at", order: "desc" }),
    [status, page],
  );

  const confirmCancel = async () => {
    if (!cancelTarget) return;
    setCancelling(true);
    try {
      await api.cancelBooking(cancelTarget.id, reason.trim() || undefined);
      toast.success("Booking cancelled");
      setCancelTarget(null);
      setReason("");
      reload();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not cancel the booking");
      setCancelTarget(null);
      reload(); // state may have changed under us
    } finally {
      setCancelling(false);
    }
  };

  return (
    <>
      <PageHeader
        title="My bookings"
        subtitle="Your full booking history."
        actions={
          <Link to="/services" className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700">
            New booking
          </Link>
        }
      />

      <div className="mb-4 max-w-xs">
        <Select label="Filter by status" value={status} onChange={(e) => setStatus(e.target.value as BookingStatus | "")}>
          <option value="">All statuses</option>
          {BOOKING_STATUSES.map((s) => (
            <option key={s} value={s}>
              {statusLabel(s)}
            </option>
          ))}
        </Select>
      </div>

      {loading && !data && <Spinner className="py-20" label="Loading bookings…" />}
      {error && <ErrorState error={error} onRetry={reload} />}

      {data && data.items.length === 0 && (
        <EmptyState
          title={status ? `No ${statusLabel(status).toLowerCase()} bookings` : "No bookings yet"}
          message={status ? "Try another status filter." : "When you book a service it will show up here."}
          action={!status ? <Link to="/services" className="font-medium text-brand-600 hover:underline">Browse services</Link> : undefined}
        />
      )}

      {data && data.items.length > 0 && (
        <div className={loading ? "opacity-60 transition" : "transition"}>
          <TableWrap>
            <thead>
              <tr>
                <Th>Service</Th>
                <Th>When</Th>
                <Th>Price</Th>
                <Th>Status</Th>
                <Th />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((b) => (
                <tr key={b.id} className="hover:bg-slate-50">
                  <Td className="font-medium">{b.service.name}</Td>
                  <Td className="whitespace-nowrap">{dateTime(b.scheduled_at)}</Td>
                  <Td>{money(b.total_price)}</Td>
                  <Td>
                    <StatusBadge status={b.status} />
                  </Td>
                  <Td className="text-right whitespace-nowrap">
                    <Button variant="ghost" size="sm" onClick={() => setOpenId(b.id)}>
                      Details
                    </Button>
                    {b.can_cancel && (
                      <Button variant="ghost" size="sm" className="text-red-600" onClick={() => setCancelTarget(b)}>
                        Cancel
                      </Button>
                    )}
                  </Td>
                </tr>
              ))}
            </tbody>
          </TableWrap>
          <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
        </div>
      )}

      {openId !== null && <BookingDetailModal bookingId={openId} onClose={() => setOpenId(null)} />}

      {cancelTarget && (
        <Modal title="Cancel this booking?" onClose={() => setCancelTarget(null)}>
          <p className="text-sm text-slate-600">
            {cancelTarget.service.name} on {dateTime(cancelTarget.scheduled_at)}. This can't be undone.
          </p>
          <div className="mt-4">
            <Textarea label="Reason (optional)" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} />
          </div>
          <div className="mt-5 flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setCancelTarget(null)}>
              Keep booking
            </Button>
            <Button variant="danger" loading={cancelling} onClick={confirmCancel}>
              Yes, cancel it
            </Button>
          </div>
        </Modal>
      )}
    </>
  );
}
