import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "../../core/api/client";
import { ErrorState, LoadingSkeleton, PermissionDeniedState } from "../../components/feedback/States";
import { useAuthStore } from "../../core/auth/useAuthStore";

export function SettingsPage() {
  const canManage = useAuthStore((s) => s.hasPermission("settings.manage"));
  const canReadUsers = useAuthStore((s) => s.hasPermission("users.read"));
  const [credName, setCredName] = useState("");
  const [newRawKey, setNewRawKey] = useState("");
  const queryClient = useQueryClient();

  const { data: org, isLoading, error, refetch } = useQuery({
    queryKey: ["org-current"],
    queryFn: () => apiRequest("/organizations/current"),
  });

  const { data: users } = useQuery({
    queryKey: ["org-users"],
    enabled: canReadUsers,
    queryFn: () => apiRequest("/users"),
  });

  const { data: creds } = useQuery({
    queryKey: ["api-credentials"],
    enabled: canManage,
    queryFn: () => apiRequest("/api-credentials"),
  });

  const createCred = useMutation({
    mutationFn: () =>
      apiRequest("/api-credentials", {
        method: "POST",
        body: { name: credName, scopes: ["events.read"] },
      }),
    onSuccess: (res) => {
      setCredName("");
      setNewRawKey(res.raw_key || "");
      queryClient.invalidateQueries({ queryKey: ["api-credentials"] });
    },
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <h1 style={{ margin: 0, fontSize: "1.35rem" }}>Organization & Access Settings</h1>

      <div className="card">
        <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Organization Profile</h3>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 12, fontSize: "0.875rem" }}>
          <div><strong>Name:</strong> {org.name}</div>
          <div><strong>Slug:</strong> <span className="mono">{org.slug}</span></div>
          <div><strong>Retention Policy:</strong> {org.retention_days} days</div>
        </div>
      </div>

      {canReadUsers && (
        <div className="card">
          <h3 style={{ marginTop: 0, fontSize: "1rem" }}>Team Members</h3>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Roles</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {(users || []).map((u) => (
                  <tr key={u.id}>
                    <td style={{ fontWeight: 500 }}>{u.full_name}</td>
                    <td>{u.email}</td>
                    <td>{u.roles.join(", ")}</td>
                    <td>{u.membership_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {canManage ? (
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <h3 style={{ margin: 0, fontSize: "1rem" }}>API Credentials</h3>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createCred.mutate();
            }}
            style={{ display: "flex", gap: 10 }}
          >
            <input
              className="input"
              required
              style={{ maxWidth: 260 }}
              placeholder="Credential name"
              value={credName}
              onChange={(e) => setCredName(e.target.value)}
            />
            <button type="submit" className="btn btn-primary" disabled={createCred.isPending}>
              Create Key
            </button>
          </form>
          {newRawKey && (
            <div style={{ padding: 10, background: "var(--success-soft)", borderRadius: "var(--radius-sm)", fontSize: "0.85rem" }}>
              <strong>New API Key:</strong> <span className="mono">{newRawKey}</span>
            </div>
          )}
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {(creds || []).map((c) => (
              <span key={c.id} className="badge" style={{ background: "var(--surface-secondary)", padding: "6px 10px" }}>
                {c.name} ({c.key_prefix}...) {c.revoked_at ? "[REVOKED]" : ""}
              </span>
            ))}
          </div>
        </div>
      ) : (
        <PermissionDeniedState permission="settings.manage" />
      )}
    </div>
  );
}
