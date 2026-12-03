import { dateTime, money } from "@/lib/format";
import type { Booking } from "@/lib/types";
import { StatusBadge } from "./ui";

export function BookingRow({ booking, onClick }: { booking: Booking; onClick?: () => void }) {
  return (
    <button
      onClick={onClick}
      className="flex w-full items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3 text-left transition hover:border-brand-500 hover:shadow-sm"
    >
      <div className="min-w-0">
        <p className="truncate font-medium">{booking.service.name}</p>
        <p className="text-sm text-slate-500">{dateTime(booking.scheduled_at)}</p>
      </div>
      <div className="flex shrink-0 items-center gap-3">
        <span className="hidden text-sm font-medium sm:inline">{money(booking.total_price)}</span>
        <StatusBadge status={booking.status} />
      </div>
    </button>
  );
}
