import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useParams } from "react-router-dom";
import { z } from "zod";
import { useAuth } from "@/auth/AuthContext";
import { useToast } from "@/components/Toast";
import { Alert, Button, Card, ErrorState, Input, PageHeader, Spinner, Textarea } from "@/components/ui";
import { useFetch } from "@/hooks/useFetch";
import { api } from "@/lib/api";
import { applyApiErrors, PHONE_REGEX } from "@/lib/forms";
import { duration, money, toLocalInputValue } from "@/lib/format";

const MIN_LEAD_MINUTES = 30; // keep in sync with BOOKING_MIN_LEAD_MINUTES on the API

const schema = z.object({
  scheduled_local: z
    .string()
    .min(1, "Choose a date and time")
    .refine((v) => !Number.isNaN(new Date(v).getTime()), "Enter a valid date and time")
    .refine((v) => new Date(v).getTime() >= Date.now() + MIN_LEAD_MINUTES * 60_000, `Pick a time at least ${MIN_LEAD_MINUTES} minutes from now`)
    .refine((v) => new Date(v).getMinutes() % 15 === 0, "Start time must be on a 15-minute mark (:00, :15, :30, :45)"),
  contact_phone: z.string().trim().min(1, "Contact phone is required").regex(PHONE_REGEX, "Enter a valid phone number"),
  address: z.string().trim().max(255, "Address is too long"),
  notes: z.string().trim().max(2000, "Notes are too long"),
});
type FormData = z.infer<typeof schema>;

export default function BookingCreate() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const { data: service, loading, error, reload } = useFetch(() => api.getService(id!), [id]);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: { scheduled_local: "", contact_phone: user?.phone ?? "", address: "", notes: "" },
  });

  if (loading) return <Spinner className="py-24" label="Loading service…" />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!service) return null;
  if (!service.is_available)
    return (
      <div className="mx-auto max-w-xl">
        <Alert tone="info">
          {service.name} is temporarily unavailable. <Link to="/services" className="font-medium underline">Browse other services</Link>
        </Alert>
      </div>
    );

  const minValue = toLocalInputValue(new Date(Date.now() + MIN_LEAD_MINUTES * 60_000));

  const onSubmit = async (data: FormData) => {
    setServerError(null);
    try {
      await api.createBooking({
        service_id: service.id,
        scheduled_at: new Date(data.scheduled_local).toISOString(), // local wall time -> UTC instant
        contact_phone: data.contact_phone,
        address: data.address || undefined,
        notes: data.notes || undefined,
      });
      toast.success("Booking requested! We'll confirm it shortly.");
      navigate("/bookings");
    } catch (e) {
      const general = applyApiErrors(e, setError, ["contact_phone", "address", "notes"]);
      setServerError(general);
    }
  };

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title="Book a service" subtitle="Choose a time and tell us where to come." />
      <div className="grid gap-6 md:grid-cols-3">
        <Card className="h-fit md:order-2">
          <p className="text-xs font-medium text-slate-500 uppercase">You're booking</p>
          <p className="mt-1 font-semibold">{service.name}</p>
          <p className="mt-3 text-2xl font-bold">{money(service.price)}</p>
          <p className="text-sm text-slate-500">{duration(service.duration_minutes)}</p>
        </Card>

        <Card className="md:order-1 md:col-span-2">
          <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
            {serverError && <Alert>{serverError}</Alert>}
            <Input
              label="Date & time"
              type="datetime-local"
              min={minValue}
              step={900}
              hint="Times are in your local timezone, on 15-minute marks."
              error={errors.scheduled_local?.message}
              {...register("scheduled_local")}
            />
            <Input label="Contact phone" type="tel" placeholder="+977 98XXXXXXXX" error={errors.contact_phone?.message} {...register("contact_phone")} />
            <Input label="Service address (optional)" placeholder="Street, city" error={errors.address?.message} {...register("address")} />
            <Textarea label="Notes (optional)" placeholder="Anything we should know?" error={errors.notes?.message} {...register("notes")} />
            <div className="flex gap-3 pt-2">
              <Button type="submit" loading={isSubmitting}>
                Confirm booking
              </Button>
              <Button type="button" variant="secondary" onClick={() => navigate(-1)}>
                Cancel
              </Button>
            </div>
          </form>
        </Card>
      </div>
    </div>
  );
}
