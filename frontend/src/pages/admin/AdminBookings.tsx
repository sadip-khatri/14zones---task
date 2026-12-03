import { useEffect, useState } from "react";
import { BookingDetailModal } from "@/components/BookingDetailModal";
import { useToast } from "@/components/Toast";
import { Button, Card, EmptyState, ErrorState, Input, Modal, PageHeader, Pagination, Select, Spinner, StatusBadge, TableWrap, Td, Textarea, Th } from "@/components/ui";
import { useDebounced, useFetch } from "@/hooks/useFetch";
import { ApiError, api } from "@/lib/api";
import { dateTime, dayEndIso, dayStartIso, money, statusLabel } from "@/lib/format";
import { BOOKING_STATUSES, type Booking, type BookingStatus } from "@/lib/types";

const ACTION_LABEL: Record<BookingStatus, string> = {
  PENDING: "Reopen",
  CONFIRMED: "Confirm",
  IN_PROGRESS: "Start",
  COMPLETED: "Complete",
  CANCELLED: "Cancel",
};

export default function AdminBookings() {
  const toast = useToast();
  const [status, setStatus] = useState<BookingStatus | "">("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("scheduled_at:desc");
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState<number | null>(null);
  const [change, setChange] = useState<{ booking: Booking; target: BookingStatus } | null>(null);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const dq = useDebounced(q);
  const [sort_by, order] = sort.split(":") as [string, "asc" | "desc"];

  useEffect(() => setPage(1), [status, from, to, dq, sort]);

  const rangeInvalid = !!from && !!to && from > to;
  const { data, loading, error, reload } = useFetch(
    () =>
      api.adminBookings({
        status: status || undefined,
        // Local calendar days -> exact UTC instants, so "today" means the admin's today.
        date_from: from ? dayStartIso(from) : undefined,
        date_to: to ? dayEndIso(to) : undefined,
        q: dq,
        sort_by,
        order,
        page,
        page_size: 10,
      }),
    [status, from, to, dq, sort, page],
  );

  const apply = async () => {
    if (!change) return;
    setSaving(true);
    try {
      await api.adminUpdateStatus(change.booking.id, change.target, note.trim() || undefined);
      toast.success(`Booking #${change.booking.id} → ${statusLabel(change.target)}`);
      setChange(null);
      setNote("");
      reload();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not update the booking");
      setChange(null);
      reload();
    } finally {
      setSaving(false);
    }
  };

  const clear = () => {
    setStatus("");
    setFrom("");
    setTo("");
    setQ("");
  };
  const filtered = !!(status || from || to || q);

  return (
    <>
      <PageHeader title="Bookings" subtitle="Review every customer booking and move it through its lifecycle." />

      <Card className="mb-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Input label="Search" placeholder="Customer or service" value={q} onChange={(e) => setQ(e.target.value)} />
          <Select label="Status" value={status} onChange={(e) => setStatus(e.target.value as BookingStatus | "")}>
            <option value="">All statuses</option>
            {BOOKING_STATUSES.map((s) => (
              <option key={s} value={s}>
                {statusLabel(s)}
              </option>
            ))}
          </Select>
          <Input label="From" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
          <Input label="To" type="date" value={to} error={rangeInvalid ? "“To” is before “From”" : undefined} onChange={(e) => setTo(e.target.value)} />
          <Select label="Sort" value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="scheduled_at:desc">Appointment: latest first</option>
            <option value="scheduled_at:asc">Appointment: soonest first</option>
            <option value="created_at:desc">Newest requests</option>
            <option value="total_price:desc">Highest value</option>
          </Select>
        </div>
        {filtered && (
          <div className="mt-3">
            <Button variant="ghost" size="sm" onClick={clear}>
              Clear filters
            </Button>
          </div>
        )}
      </Card>

      {loading && !data && <Spinner className="py-20" label="Loading bookings…" />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && data.items.length === 0 && <EmptyState title="No bookings found" message={filtered ? "No bookings match these filters." : "Bookings will appear here once customers make them."} />}

      {data && data.items.length > 0 && (
        <div className={loading ? "opacity-60 transition" : "transition"}>
          <TableWrap>
            <thead>
              <tr>
                <Th>#</Th>
                <Th>Customer</Th>
                <Th>Service</Th>
                <Th>When</Th>
                <Th>Total</Th>
                <Th>Status</Th>
                <Th>Actions</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((b) => (
                <tr key={b.id} className="hover:bg-slate-50">
                  <Td className="text-slate-500">{b.id}</Td>
                  <Td>
                    <p className="font-medium">{b.customer.full_name}</p>
                    <p className="text-xs text-slate-500">{b.customer.email}</p>
                  </Td>
                  <Td>{b.service.name}</Td>
                  <Td className="whitespace-nowrap">{dateTime(b.scheduled_at)}</Td>
                  <Td>{money(b.total_price)}</Td>
                  <Td>
                    <StatusBadge status={b.status} />
                  </Td>
                  <Td>
                    <div className="flex flex-wrap gap-1">
                      <Button variant="ghost" size="sm" onClick={() => setOpenId(b.id)}>
                        Details
                      </Button>
                      {b.allowed_next_statuses.map((t) => (
                        <Button
                          key={t}
                          size="sm"
                          variant={t === "CANCELLED" ? "danger" : "secondary"}
                          onClick={() => {
                            setChange({ booking: b, target: t });
                            setNote("");
                          }}
                        >
                          {ACTION_LABEL[t]}
                        </Button>
                      ))}
                    </div>
                  </Td>
                </tr>
              ))}
            </tbody>
          </TableWrap>
          <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
        </div>
      )}

      {openId !== null && <BookingDetailModal bookingId={openId} showCustomer onClose={() => setOpenId(null)} />}

      {change && (
        <Modal title={`${ACTION_LABEL[change.target]} booking #${change.booking.id}?`} onClose={() => setChange(null)}>
          <p className="text-sm text-slate-600">
            {change.booking.customer.full_name} · {change.booking.service.name}
            <br />
            Status will change from <strong>{statusLabel(change.booking.status)}</strong> to <strong>{statusLabel(change.target)}</strong>.
          </p>
          <div className="mt-4">
            <Textarea label="Note (optional)" hint="Saved in the booking history." value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} />
          </div>
          <div className="mt-5 flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setChange(null)}>
              Back
            </Button>
            <Button variant={change.target === "CANCELLED" ? "danger" : "primary"} loading={saving} onClick={apply}>
              Confirm
            </Button>
          </div>
        </Modal>
      )}
    </>
  );
}
