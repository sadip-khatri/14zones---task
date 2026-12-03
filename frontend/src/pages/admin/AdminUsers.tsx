import { useEffect, useState } from "react";
import { Badge, EmptyState, ErrorState, Input, PageHeader, Pagination, Select, Spinner, TableWrap, Td, Th } from "@/components/ui";
import { useDebounced, useFetch } from "@/hooks/useFetch";
import { api } from "@/lib/api";
import { dateOnly } from "@/lib/format";
import type { Role } from "@/lib/types";

export default function AdminUsers() {
  const [q, setQ] = useState("");
  const [role, setRole] = useState<Role | "">("");
  const [page, setPage] = useState(1);
  const dq = useDebounced(q);
  useEffect(() => setPage(1), [dq, role]);

  const { data, loading, error, reload } = useFetch(
    () => api.listUsers({ q: dq, role: role || undefined, page, page_size: 10, sort_by: "created_at", order: "desc" }),
    [dq, role, page],
  );

  return (
    <>
      <PageHeader title="Users" subtitle="Everyone with an account." />
      <div className="mb-4 grid max-w-xl gap-4 sm:grid-cols-2">
        <Input label="Search" placeholder="Name or email" value={q} onChange={(e) => setQ(e.target.value)} />
        <Select label="Role" value={role} onChange={(e) => setRole(e.target.value as Role | "")}>
          <option value="">All roles</option>
          <option value="CUSTOMER">Customers</option>
          <option value="ADMIN">Admins</option>
        </Select>
      </div>

      {loading && !data && <Spinner className="py-20" label="Loading users…" />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && data.items.length === 0 && <EmptyState title="No users found" message="Try a different search." />}
      {data && data.items.length > 0 && (
        <div className={loading ? "opacity-60 transition" : "transition"}>
          <TableWrap>
            <thead>
              <tr>
                <Th>Name</Th>
                <Th>Email</Th>
                <Th>Phone</Th>
                <Th>Role</Th>
                <Th>Joined</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50">
                  <Td className="font-medium">{u.full_name}</Td>
                  <Td>{u.email}</Td>
                  <Td>{u.phone ?? "—"}</Td>
                  <Td>
                    <Badge tone={u.role === "ADMIN" ? "brand" : "slate"}>{u.role === "ADMIN" ? "Admin" : "Customer"}</Badge>
                    {!u.is_active && <Badge tone="red">Inactive</Badge>}
                  </Td>
                  <Td className="whitespace-nowrap">{dateOnly(u.created_at)}</Td>
                </tr>
              ))}
            </tbody>
          </TableWrap>
          <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
        </div>
      )}
    </>
  );
}
