import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Button, Card, EmptyState, ErrorState, Input, PageHeader, Pagination, Select, Spinner } from "@/components/ui";
import { useDebounced, useFetch } from "@/hooks/useFetch";
import { api } from "@/lib/api";
import { duration, money } from "@/lib/format";

const SORTS = [
  { value: "created_at:desc", label: "Newest" },
  { value: "price:asc", label: "Price: low to high" },
  { value: "price:desc", label: "Price: high to low" },
  { value: "name:asc", label: "Name A–Z" },
  { value: "duration_minutes:asc", label: "Shortest first" },
];

export default function ServiceList() {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [sort, setSort] = useState(SORTS[0].value);
  const [page, setPage] = useState(1);
  const debouncedQ = useDebounced(q);
  const debouncedMin = useDebounced(minPrice);
  const debouncedMax = useDebounced(maxPrice);

  // Any filter change returns to page 1.
  useEffect(() => setPage(1), [debouncedQ, category, debouncedMin, debouncedMax, sort]);

  const categories = useFetch(() => api.categories(), []);
  const [sort_by, order] = sort.split(":") as [string, "asc" | "desc"];
  const { data, loading, error, reload } = useFetch(
    () =>
      api.listServices({
        q: debouncedQ,
        category,
        min_price: debouncedMin ? Number(debouncedMin) : undefined,
        max_price: debouncedMax ? Number(debouncedMax) : undefined,
        sort_by,
        order,
        page,
        page_size: 9,
      }),
    [debouncedQ, category, debouncedMin, debouncedMax, sort, page],
  );

  const reset = () => {
    setQ("");
    setCategory("");
    setMinPrice("");
    setMaxPrice("");
    setSort(SORTS[0].value);
  };
  const filtered = !!(q || category || minPrice || maxPrice);

  return (
    <>
      <PageHeader title="Services" subtitle="Find the right professional and book a time that suits you." />

      <Card className="mb-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="lg:col-span-2">
            <Input label="Search" placeholder="e.g. cleaning, plumbing…" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <Select label="Category" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All categories</option>
            {categories.data?.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </Select>
          <Select label="Sort by" value={sort} onChange={(e) => setSort(e.target.value)}>
            {SORTS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </Select>
          <div className="grid grid-cols-2 gap-2">
            <Input label="Min $" type="number" min={0} value={minPrice} onChange={(e) => setMinPrice(e.target.value)} />
            <Input label="Max $" type="number" min={0} value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} />
          </div>
        </div>
      </Card>

      {loading && !data && <Spinner className="py-20" label="Loading services…" />}
      {error && <ErrorState error={error} onRetry={reload} />}

      {data && data.items.length === 0 && (
        <EmptyState
          title="No services found"
          message={filtered ? "Try different keywords or clear your filters." : "Check back soon — new services are added regularly."}
          action={filtered ? <Button variant="secondary" onClick={reset}>Clear filters</Button> : undefined}
        />
      )}

      {data && data.items.length > 0 && (
        <div className={loading ? "opacity-60 transition" : "transition"}>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((s) => (
              <Link key={s.id} to={`/services/${s.id}`} className="group">
                <Card className="flex h-full flex-col transition group-hover:border-brand-500 group-hover:shadow-md">
                  <div className="mb-2 flex items-start justify-between gap-2">
                    <Badge tone="brand">{s.category}</Badge>
                    {!s.is_available && <Badge tone="amber">Unavailable</Badge>}
                  </div>
                  <h2 className="text-lg font-semibold group-hover:text-brand-700">{s.name}</h2>
                  <p className="mt-1 line-clamp-3 flex-1 text-sm text-slate-600">{s.description || "No description provided."}</p>
                  <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                    <span className="text-lg font-bold">{money(s.price)}</span>
                    <span className="text-sm text-slate-500">{duration(s.duration_minutes)}</span>
                  </div>
                </Card>
              </Link>
            ))}
          </div>
          <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
        </div>
      )}
    </>
  );
}
