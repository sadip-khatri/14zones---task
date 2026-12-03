import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useToast } from "@/components/Toast";
import { Alert, Badge, Button, EmptyState, ErrorState, Input, Modal, PageHeader, Pagination, Spinner, TableWrap, Td, Textarea, Th } from "@/components/ui";
import { useDebounced, useFetch } from "@/hooks/useFetch";
import { ApiError, api } from "@/lib/api";
import { applyApiErrors } from "@/lib/forms";
import { duration, money } from "@/lib/format";
import type { Service, ServiceInput } from "@/lib/types";

const num = (label: string) => z.number({ error: `${label} is required` });

const schema = z.object({
  name: z.string().trim().min(2, "Name must be at least 2 characters").max(150),
  category: z.string().trim().min(2, "Category must be at least 2 characters").max(60),
  description: z.string().max(5000),
  price: num("Price").min(0, "Price cannot be negative").max(99_999_999, "Price is too large"),
  duration_minutes: num("Duration").int("Use whole minutes").min(1, "At least 1 minute").max(1440, "At most 24 hours"),
  max_bookings_per_slot: num("Capacity").int("Use a whole number").min(1, "At least 1").max(1000),
  is_available: z.boolean(),
});
type FormData = z.infer<typeof schema>;

function ServiceForm({ service, onClose, onSaved }: { service: Service | null; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [serverError, setServerError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: service
      ? {
          name: service.name,
          category: service.category,
          description: service.description,
          price: Number(service.price),
          duration_minutes: service.duration_minutes,
          max_bookings_per_slot: service.max_bookings_per_slot,
          is_available: service.is_available,
        }
      : { name: "", category: "", description: "", price: undefined, duration_minutes: 60, max_bookings_per_slot: 1, is_available: true },
  });

  const onSubmit = async (data: FormData) => {
    setServerError(null);
    try {
      if (service) await api.updateService(service.id, data);
      else await api.createService(data);
      toast.success(service ? "Service updated" : "Service created");
      onSaved();
    } catch (e) {
      setServerError(applyApiErrors(e, setError, Object.keys(schema.shape)));
    }
  };

  return (
    <Modal title={service ? `Edit “${service.name}”` : "New service"} onClose={onClose}>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        {serverError && <Alert>{serverError}</Alert>}
        <Input label="Name" error={errors.name?.message} {...register("name")} />
        <Input label="Category" list="category-suggestions" error={errors.category?.message} {...register("category")} />
        <Textarea label="Description" error={errors.description?.message} {...register("description")} />
        <div className="grid grid-cols-3 gap-3">
          <Input label="Price ($)" type="number" step="0.01" min={0} error={errors.price?.message} {...register("price", { valueAsNumber: true })} />
          <Input label="Minutes" type="number" min={1} error={errors.duration_minutes?.message} {...register("duration_minutes", { valueAsNumber: true })} />
          <Input label="Spots / slot" type="number" min={1} error={errors.max_bookings_per_slot?.message} {...register("max_bookings_per_slot", { valueAsNumber: true })} />
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" className="h-4 w-4 rounded border-slate-300" {...register("is_available")} />
          Available for booking
        </label>
        <div className="flex justify-end gap-3 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={isSubmitting}>
            {service ? "Save changes" : "Create service"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export default function AdminServices() {
  const toast = useToast();
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Service | "new" | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const dq = useDebounced(q);
  useEffect(() => setPage(1), [dq]);

  const { data, loading, error, reload } = useFetch(
    () => api.listServices({ q: dq, include_inactive: true, page, page_size: 10, sort_by: "created_at", order: "desc" }),
    [dq, page],
  );

  const mutate = async (id: number, patch: Partial<ServiceInput> & { is_active?: boolean }, okMessage: string) => {
    setBusyId(id);
    try {
      await api.updateService(id, patch);
      toast.success(okMessage);
      reload();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Update failed");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      <PageHeader title="Manage services" subtitle="Create, price and control availability of what you offer." actions={<Button onClick={() => setEditing("new")}>+ New service</Button>} />

      <div className="mb-4 max-w-sm">
        <Input label="Search" placeholder="Name or description" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>

      {loading && !data && <Spinner className="py-20" label="Loading services…" />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && data.items.length === 0 && (
        <EmptyState title="No services" message={q ? "Nothing matches your search." : "Create your first service to get started."} action={!q ? <Button onClick={() => setEditing("new")}>+ New service</Button> : undefined} />
      )}

      {data && data.items.length > 0 && (
        <div className={loading ? "opacity-60 transition" : "transition"}>
          <TableWrap>
            <thead>
              <tr>
                <Th>Service</Th>
                <Th>Price</Th>
                <Th>Duration</Th>
                <Th>Spots</Th>
                <Th>Status</Th>
                <Th />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((s) => (
                <tr key={s.id} className={s.is_active ? "hover:bg-slate-50" : "bg-slate-50 text-slate-500"}>
                  <Td>
                    <p className="font-medium">{s.name}</p>
                    <p className="text-xs text-slate-500">{s.category}</p>
                  </Td>
                  <Td>{money(s.price)}</Td>
                  <Td className="whitespace-nowrap">{duration(s.duration_minutes)}</Td>
                  <Td>{s.max_bookings_per_slot}</Td>
                  <Td>
                    <div className="flex flex-col items-start gap-1">
                      {s.is_active ? <Badge tone="green">Active</Badge> : <Badge tone="red">Deactivated</Badge>}
                      {s.is_active && !s.is_available && <Badge tone="amber">Unavailable</Badge>}
                    </div>
                  </Td>
                  <Td className="text-right whitespace-nowrap">
                    <Button variant="ghost" size="sm" onClick={() => setEditing(s)}>
                      Edit
                    </Button>
                    {s.is_active && (
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={busyId === s.id}
                        onClick={() => mutate(s.id, { is_available: !s.is_available }, s.is_available ? "Marked unavailable" : "Marked available")}
                      >
                        {s.is_available ? "Pause" : "Resume"}
                      </Button>
                    )}
                    <Button
                      variant="ghost"
                      size="sm"
                      className={s.is_active ? "text-red-600" : "text-green-700"}
                      disabled={busyId === s.id}
                      onClick={() =>
                        s.is_active
                          ? window.confirm(`Deactivate “${s.name}”? Customers will no longer see it; existing bookings are kept.`) &&
                            api
                              .deleteService(s.id)
                              .then(() => {
                                toast.success("Service deactivated");
                                reload();
                              })
                              .catch((e) => toast.error(e instanceof ApiError ? e.message : "Failed"))
                          : mutate(s.id, { is_active: true }, "Service reactivated")
                      }
                    >
                      {s.is_active ? "Deactivate" : "Reactivate"}
                    </Button>
                  </Td>
                </tr>
              ))}
            </tbody>
          </TableWrap>
          <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
        </div>
      )}

      {editing && (
        <ServiceForm
          service={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            reload();
          }}
        />
      )}
    </>
  );
}
