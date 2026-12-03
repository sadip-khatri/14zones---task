import type {
  AdminStats,
  Booking,
  BookingStatus,
  BookingSummary,
  Page,
  Role,
  Service,
  ServiceInput,
  TokenResponse,
  User,
} from "./types";

const BASE_URL = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000/api/v1";
const TOKEN_KEY = "booking.token";

export interface FieldError {
  field: string;
  message: string;
}

/** Error thrown for any non-2xx response; mirrors the backend's `{error: {code, message, details}}`. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: FieldError[] | Record<string, unknown> | null,
  ) {
    super(message);
  }

  get fieldErrors(): FieldError[] {
    return Array.isArray(this.details) ? (this.details as FieldError[]) : [];
  }
}

export const tokenStore = {
  get: () => {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set: (token: string) => {
    try {
      localStorage.setItem(TOKEN_KEY, token);
    } catch {
      /* storage unavailable (private mode) – session just won't persist */
    }
  },
  clear: () => {
    try {
      localStorage.removeItem(TOKEN_KEY);
    } catch {
      /* ignore */
    }
  },
};

let onUnauthorized: (() => void) | null = null;
export const setUnauthorizedHandler = (fn: (() => void) | null) => {
  onUnauthorized = fn;
};

type Query = Record<string, string | number | boolean | undefined | null>;

function toQuery(params?: Query): string {
  if (!params) return "";
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

async function request<T>(method: string, path: string, opts: { body?: unknown; params?: Query } = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  const token = tokenStore.get();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";

  let res: Response;
  try {
    res = await fetch(`${BASE_URL}${path}${toQuery(opts.params)}`, {
      method,
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the server. Check your connection and try again.");
  }

  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = data?.error;
    // A rejected token on an authenticated call means the session is over.
    if (res.status === 401 && token && err?.code !== "invalid_credentials") onUnauthorized?.();
    throw new ApiError(res.status, err?.code ?? "http_error", err?.message ?? `Request failed (${res.status})`, err?.details);
  }
  return data as T;
}

const get = <T>(path: string, params?: Query) => request<T>("GET", path, { params });
const post = <T>(path: string, body?: unknown) => request<T>("POST", path, { body });
const patch = <T>(path: string, body?: unknown) => request<T>("PATCH", path, { body });
const del = <T>(path: string) => request<T>("DELETE", path);

export interface ListParams extends Query {
  page?: number;
  page_size?: number;
  sort_by?: string;
  order?: "asc" | "desc";
}

export const api = {
  // auth
  login: (email: string, password: string) => post<TokenResponse>("/auth/login", { email, password }),
  register: (data: { email: string; full_name: string; password: string; phone?: string }) =>
    post<User>("/auth/register", data),
  me: () => get<User>("/auth/me"),

  // services
  listServices: (p: ListParams & { q?: string; category?: string; min_price?: number; max_price?: number; available_only?: boolean; include_inactive?: boolean }) =>
    get<Page<Service>>("/services", p),
  categories: () => get<string[]>("/services/categories"),
  getService: (id: number | string) => get<Service>(`/services/${id}`),
  createService: (data: ServiceInput) => post<Service>("/services", data),
  updateService: (id: number, data: Partial<ServiceInput> & { is_active?: boolean }) => patch<Service>(`/services/${id}`, data),
  deleteService: (id: number) => del<void>(`/services/${id}`),

  // bookings (customer)
  createBooking: (data: { service_id: number; scheduled_at: string; contact_phone: string; address?: string; notes?: string }) =>
    post<Booking>("/bookings", data),
  myBookings: (p: ListParams & { status?: BookingStatus; date_from?: string; date_to?: string }) => get<Page<Booking>>("/bookings", p),
  mySummary: () => get<BookingSummary>("/bookings/summary"),
  getBooking: (id: number | string) => get<Booking>(`/bookings/${id}`),
  cancelBooking: (id: number, reason?: string) => post<Booking>(`/bookings/${id}/cancel`, reason ? { reason } : undefined),

  // admin
  adminBookings: (p: ListParams & { status?: BookingStatus; date_from?: string; date_to?: string; q?: string }) =>
    get<Page<Booking>>("/admin/bookings", p),
  adminGetBooking: (id: number) => get<Booking>(`/admin/bookings/${id}`),
  adminUpdateStatus: (id: number, status: BookingStatus, note?: string) =>
    patch<Booking>(`/admin/bookings/${id}/status`, { status, note: note || undefined }),
  adminStats: () => get<AdminStats>("/admin/stats"),
  listUsers: (p: ListParams & { q?: string; role?: Role }) => get<Page<User>>("/users", p),
};
