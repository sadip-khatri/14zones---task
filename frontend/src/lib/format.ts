import type { BookingStatus } from "./types";

export const money = (value: string | number) =>
  new Intl.NumberFormat(undefined, { style: "currency", currency: "USD" }).format(Number(value));

export const dateTime = (iso: string) =>
  new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));

export const dateOnly = (iso: string) => new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(new Date(iso));

export const duration = (minutes: number) => {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return [h ? `${h} h` : "", m ? `${m} min` : ""].filter(Boolean).join(" ");
};

export const statusLabel = (s: BookingStatus) => s.replace("_", " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase());

/** `<input type="datetime-local">` value (local wall time, no zone) for a Date. */
export const toLocalInputValue = (d: Date) => {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
};

/** Local start/end of a `YYYY-MM-DD` day as ISO strings with a real UTC offset. */
export const dayStartIso = (day: string) => new Date(`${day}T00:00:00`).toISOString();
export const dayEndIso = (day: string) => new Date(`${day}T23:59:59.999`).toISOString();
