import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "../../core/api/client";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../components/feedback/States";
import { SeverityBadge } from "../../components/ui/SeverityBadge";
import { StatusBadge } from "../../components/ui/StatusBadge";

const TRANSITIONS = {
  NEW: ["OPEN", "INVESTIGATING", "FALSE_POSITIVE"],
  OPEN: ["INVESTIGATING", "CONTAINED", "RESOLVED", "FALSE_POSITIVE"],
  INVESTIGATING: ["CONTAINED", "RESOLVED", "FALSE_POSITIVE"],
  CONTAINED: ["RESOLVED", "CLOSED", "INVESTIGATING"],
  RESOLVED: ["CLOSED", "OPEN"],
  CLOSED: ["OPEN"],
  FALSE_POSITIVE: ["OPEN"],
};

export function IncidentsPage() {
  const [statusFilter, setStatusFilter] = useState("");
  const [selectedId, setSelectedId] = useState(null);
  const [noteText, setNoteText] = useState("");
  const queryClient = useQueryClient();

  const qs = statusFilter ? `?status=${statusFilter}` : "";
  const { data: incidents, isLoading, error, refetch } = useQuery({
    queryKey: ["incidents", statusFilter],
    queryFn: () => apiRequest(`/incidents${qs}`),
  });

  const activeIncident = (incidents || []).find((i) => i.id === selectedId) || (incidents || [])[0];

  const { data: notes } = useQuery({
    queryKey: ["incident-notes", activeIncident?.id],
    enabled: Boolean(activeIncident?.id),
    queryFn: () => apiRequest(`/incidents/${activeIncident.id}/notes`),
  });

  const { data: timeline } = useQuery({
    queryKey: ["incident-timeline", activeIncident?.id],
    enabled: Boolean(activeIncident?.id),
    queryFn: () => apiRequest(`/incidents/${activeIncident.id}/timeline`),
  });

  const transitionMutation = useMutation({
    mutationFn: ({ id, status }) =>
      apiRequest(`/incidents/${id}/transition`, {
        method: "POST",
        body: { status },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["incidents"] });
      queryClient.invalidateQueries({ queryKey: ["incident-timeline"] });
      queryClient.invalidateQueries({ queryKey: ["analytics-overview"] });
    },
  });

  const addNoteMutation = useMutation({
    mutationFn: ({ id, content }) =>
      apiRequest(`/incidents/${id}/notes`, {
        method: "POST",
        body: { content },
      }),
    onSuccess: () => {
      setNoteText("");
      queryClient.invalidateQueries({ queryKey: ["incident-notes"] });
      queryClient.invalidateQueries({ queryKey: ["incident-timeline"] });
    },
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h1 style={{ margin: 0, fontSize: "1.35rem" }}>Incidents Workspace</h1>
        <select
          className="select"
          style={{ maxWidth: 180 }}
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="">All Statuses</option>
          {Object.keys(TRANSITIONS).map((s) => (
            <option key={s} value={s}>{s.replaceAll("_", " ")}</option>
          ))}
        </select>
      </div>

      {!incidents?.length ? (
        <EmptyState
          title="No incidents found"
          description="Incidents are created automatically when detection rules match suspicious telemetry."
        />
      ) : (
        <div className="grid-2" style={{ alignItems: "start" }}>
          <div className="card" style={{ padding: 0 }}>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Incident</th>
                    <th>Severity</th>
                    <th>Status</th>
                    <th>Alerts</th>
                  </tr>
                </thead>
                <tbody>
                  {incidents.map((inc) => (
                    <tr
                      key={inc.id}
                      onClick={() => setSelectedId(inc.id)}
                      style={{
                        cursor: "pointer",
                        background:
                          activeIncident?.id === inc.id ? "var(--accent-soft)" : undefined,
                      }}
                    >
                      <td style={{ fontWeight: 500 }}>{inc.title}</td>
                      <td><SeverityBadge severity={inc.severity} /></td>
                      <td><StatusBadge status={inc.status} /></td>
                      <td>{inc.alert_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {activeIncident && (
            <div className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div>
                <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 6 }}>
                  <SeverityBadge severity={activeIncident.severity} />
                  <StatusBadge status={activeIncident.status} />
                  <span className="badge" style={{ background: "var(--surface-secondary)" }}>
                    {activeIncident.priority}
                  </span>
                </div>
                <h2 style={{ margin: 0, fontSize: "1.1rem" }}>{activeIncident.title}</h2>
                <p style={{ margin: "6px 0 0", fontSize: "0.85rem", color: "var(--text-secondary)" }}>
                  {activeIncident.description}
                </p>
              </div>

              <div>
                <div style={{ fontSize: "0.78rem", color: "var(--text-secondary)", marginBottom: 6 }}>
                  Transition State
                </div>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  {(TRANSITIONS[activeIncident.status] || []).map((nextStatus) => (
                    <button
                      key={nextStatus}
                      type="button"
                      className="btn"
                      disabled={transitionMutation.isPending}
                      onClick={() =>
                        transitionMutation.mutate({ id: activeIncident.id, status: nextStatus })
                      }
                    >
                      Move to {nextStatus.replaceAll("_", " ")}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <h4 style={{ margin: "4px 0 8px", fontSize: "0.9rem" }}>Investigation Notes</h4>
                <div style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 8 }}>
                  {(notes || []).map((n) => (
                    <div
                      key={n.id}
                      style={{
                        padding: 10,
                        borderRadius: "var(--radius-sm)",
                        background: "var(--surface-secondary)",
                        fontSize: "0.85rem",
                      }}
                    >
                      <div>{n.content}</div>
                      <div style={{ fontSize: "0.72rem", color: "var(--text-secondary)", marginTop: 4 }}>
                        {new Date(n.created_at).toLocaleString()}
                      </div>
                    </div>
                  ))}
                </div>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!noteText.trim()) return;
                    addNoteMutation.mutate({ id: activeIncident.id, content: noteText });
                  }}
                  style={{ display: "flex", gap: 8 }}
                >
                  <input
                    className="input"
                    placeholder="Add investigation note..."
                    value={noteText}
                    onChange={(e) => setNoteText(e.target.value)}
                  />
                  <button type="submit" className="btn btn-primary" disabled={addNoteMutation.isPending}>
                    Add
                  </button>
                </form>
              </div>

              <div>
                <h4 style={{ margin: "4px 0 8px", fontSize: "0.9rem" }}>Timeline</h4>
                <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  {(timeline || []).map((t) => (
                    <div
                      key={t.id}
                      style={{
                        borderLeft: "2px solid var(--accent)",
                        paddingLeft: 10,
                        fontSize: "0.82rem",
                      }}
                    >
                      <div style={{ fontWeight: 500 }}>{t.summary}</div>
                      <div style={{ fontSize: "0.72rem", color: "var(--text-secondary)" }}>
                        {new Date(t.created_at).toLocaleString()}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
