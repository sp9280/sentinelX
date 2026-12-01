import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "../../core/api/client";
import { ErrorState, LoadingSkeleton, PermissionDeniedState } from "../../components/feedback/States";
import { useAuthStore } from "../../core/auth/useAuthStore";

export function AuditPage() {
  const [page, setPage] = useState(1);
  const [actionFilter, setActionFilter] = useState("");
  const hasPerm = useAuthStore((s) => s.hasPermission("audit.read"));

  const qs = new URLSearchParams({ page: String(page), page_size: "25" });
  if (actionFilter) qs.set("action", actionFilter);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["audit", page, actionFilter],
    enabled: hasPerm,
    queryFn: () => apiRequest(`/audit?${qs.toString()}`),
  });

  if (!hasPerm) return <PermissionDeniedState permission="audit.read" />;
  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <h1 style={{ margin: 0, fontSize: "1.35rem" }}>Audit Center</h1>
        <input
          className="input"
          style={{ maxWidth: 260 }}
          placeholder="Filter by action (e.g. incident.)"
          value={actionFilter}
          onChange={(e) => {
            setPage(1);
            setActionFilter(e.target.value);
          }}
        />
      </div>

      <div className="card" style={{ padding: 0 }}>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Actor</th>
                <th>Action</th>
                <th>Resource</th>
                <th>Request ID</th>
              </tr>
            </thead>
            <tbody>
              {(data?.items || []).map((row) => (
                <tr key={row.id}>
                  <td className="mono" style={{ fontSize: "0.78rem" }}>
                    {new Date(row.created_at).toISOString().replace("T", " ").slice(0, 19)}
                  </td>
                  <td>{row.actor_email || "system"}</td>
                  <td className="mono" style={{ fontWeight: 500 }}>{row.action}</td>
                  <td>
                    {row.resource_type}
                    {row.resource_id ? ` (${row.resource_id.slice(0, 8)}...)` : ""}
                  </td>
                  <td className="mono" style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
                    {row.request_id || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
