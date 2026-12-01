import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCheck } from "lucide-react";
import { apiRequest } from "../../core/api/client";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../components/feedback/States";
import { SeverityBadge } from "../../components/ui/SeverityBadge";

export function NotificationsPage() {
  const queryClient = useQueryClient();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiRequest("/notifications"),
  });

  const markRead = useMutation({
    mutationFn: (id) => apiRequest(`/notifications/${id}/read`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const markAllRead = useMutation({
    mutationFn: () => apiRequest("/notifications/read-all", { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  const items = data?.items || [];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h1 style={{ margin: 0, fontSize: "1.35rem" }}>
          Notification Center ({data?.unread_count || 0} unread)
        </h1>
        <button
          type="button"
          className="btn"
          disabled={!data?.unread_count || markAllRead.isPending}
          onClick={() => markAllRead.mutate()}
        >
          <CheckCheck size={15} /> Mark All Read
        </button>
      </div>

      {!items.length ? (
        <EmptyState
          title="No notifications"
          description="You will receive alerts here when detection rules create or escalate incidents."
        />
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {items.map((n) => (
            <div
              key={n.id}
              className="card"
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: 12,
                borderLeft: n.is_read ? undefined : "4px solid var(--accent)",
              }}
            >
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
                  <SeverityBadge severity={n.severity} />
                  <strong>{n.title}</strong>
                </div>
                <div style={{ fontSize: "0.85rem", color: "var(--text-secondary)" }}>{n.message}</div>
                <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)", marginTop: 4 }}>
                  {new Date(n.created_at).toLocaleString()}
                </div>
              </div>
              {!n.is_read && (
                <button type="button" className="btn" onClick={() => markRead.mutate(n.id)}>
                  Mark Read
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
