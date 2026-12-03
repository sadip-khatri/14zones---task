export type Role = "CUSTOMER" | "ADMIN";

export type BookingStatus = "PENDING" | "CONFIRMED" | "IN_PROGRESS" | "COMPLETED" | "CANCELLED";

export const BOOKING_STATUSES: BookingStatus[] = ["PENDING", "CONFIRMED", "IN_PROGRESS", "COMPLETED", "CANCELLED"];

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Service {
  id: number;
  name: string;
  description: string;
  category: string;
  price: string; // decimal serialised as string by the API
  duration_minutes: number;
  max_bookings_per_slot: number;
  is_active: boolean;
  is_available: boolean;
  created_at: string;
  updated_at: string;
}

export interface ServiceInput {
  name: string;
  description: string;
  category: string;
  price: number;
  duration_minutes: number;
  max_bookings_per_slot: number;
  is_available: boolean;
}

export interface StatusHistory {
  id: number;
  from_status: BookingStatus | null;
  to_status: BookingStatus;
  note: string | null;
  changed_by_id: number | null;
  created_at: string;
}

export interface Booking {
  id: number;
  status: BookingStatus;
  scheduled_at: string;
  contact_phone: string;
  address: string | null;
  notes: string | null;
  total_price: string;
  created_at: string;
  updated_at: string;
  service: { id: number; name: string; category: string; duration_minutes: number };
  customer: { id: number; email: string; full_name: string };
  allowed_next_statuses: BookingStatus[];
  can_cancel: boolean;
  history?: StatusHistory[];
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface BookingSummary {
  total: number;
  by_status: Record<BookingStatus, number>;
  upcoming: Booking[];
}

export interface AdminStats {
  total_bookings: number;
  by_status: Record<BookingStatus, number>;
  revenue_completed: string;
  revenue_pipeline: string;
  active_services: number;
  total_customers: number;
  bookings_today: number;
}
