import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, Copy, Play, X } from "lucide-react";
import { apiRequest } from "../../core/api/client";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../components/feedback/States";
import { SeverityBadge } from "../../components/ui/SeverityBadge";

export function EventsPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState("");
  const [category, setCategory] = useState("");
  const [selectedEvent, setSelectedEvent] = useState(null);
  const [copiedId, setCopiedId] = useState("");
  const queryClient = useQueryClient();

  const qs = new URLSearchParams({ page: String(page), page_size: "25" });
  if (search) qs.set("search", search);
  if (severity) qs.set("severity", severity);
  if (category) qs.set("category", category);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["events", page, search, severity, category],
    queryFn: () => apiRequest(`/events?${qs.toString()}`),
  });

  const { data: savedSearches } = useQuery({
    queryKey: ["saved-searches"],
    queryFn: () => apiRequest("/saved-searches"),
  });

  const replayMutation = useMutation({
    mutationFn: () =>
      apiRequest("/events/replay", {
        method: "POST",
        body: { scenario: "brute_force_ssh", count: 5, seed: Math.floor(Math.random() * 10000) },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
      queryClient.invalidateQueries({ queryKey: ["incidents"] });
      queryClient.invalidateQueries({ queryKey: ["analytics-overview"] });
    },
  });

  const saveSearchMutation = useMutation({
    mutationFn: (name) =>
      apiRequest("/saved-searches", {
        method: "POST",
        body: { name, query_params: { search, severity, category } },
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["saved-searches"] }),
  });

  const copyId = (id) => {
    navigator.clipboard?.writeText(id);
    setCopiedId(id);
    setTimeout(() => setCopiedId(""), 1500);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <h1 style={{ margin: 0, fontSize: "1.35rem" }}>Event Explorer</h1>
        <div style={{ display: "flex", gap: 8 }}>
          <button
            type="button"
            className="btn"
            onClick={() => {
              const name = window.prompt("Name this saved search:");
              if (name) saveSearchMutation.mutate(name);
            }}
          >
            <Bookmark size={14} /> Save Search
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={replayMutation.isPending}
            onClick={() => replayMutation.mutate()}
          >
            <Play size={14} /> {replayMutation.isPending ? "Simulating..." : "Simulate SSH Burst"}
          </button>
        </div>
      </div>

      <div className="card" style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
        <input
          className="input"
          style={{ maxWidth: 260 }}
          placeholder="Search type, source, actor, IP..."
          value={search}
          onChange={(e) => {
            setPage(1);
            setSearch(e.target.value);
          }}
        />
        <select
          className="select"
          style={{ maxWidth: 160 }}
          value={severity}
          onChange={(e) => {
            setPage(1);
            setSeverity(e.target.value);
          }}
        >
          <option value="">All Severities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
          <option value="informational">Informational</option>
        </select>
        <select
          className="select"
          style={{ maxWidth: 170 }}
          value={category}
          onChange={(e) => {
            setPage(1);
            setCategory(e.target.value);
          }}
        >
          <option value="">All Categories</option>
          <option value="authentication">Authentication</option>
          <option value="network">Network</option>
          <option value="system">System</option>
          <option value="database">Database</option>
          <option value="application">Application</option>
        </select>

        {(savedSearches || []).map((s) => (
          <button
            key={s.id}
            type="button"
            className="btn"
            style={{ fontSize: "0.75rem", padding: "4px 10px" }}
            onClick={() => {
              setSearch(s.query_params.search || "");
              setSeverity(s.query_params.severity || "");
              setCategory(s.query_params.category || "");
              setPage(1);
            }}
          >
            {s.name}
          </button>
        ))}
      </div>

      {isLoading ? (
        <LoadingSkeleton rows={7} />
      ) : error ? (
        <ErrorState message={error.message} onRetry={refetch} />
      ) : !data?.items?.length ? (
        <EmptyState
          title="No security events match these filters"
          description="Adjust your search filters or simulate synthetic events to populate the stream."
        />
      ) : (
        <div className="card" style={{ padding: 0 }}>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Occurred (UTC)</th>
                  <th>Severity</th>
                  <th>Event Type</th>
                  <th>Category</th>
                  <th>Actor</th>
                  <th>Source IP</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((ev) => (
                  <tr
                    key={ev.id}
                    onClick={() => setSelectedEvent(ev)}
                    style={{ cursor: "pointer" }}
                  >
                    <td className="mono" style={{ fontSize: "0.78rem", whiteSpace: "nowrap" }}>
                      {new Date(ev.occurred_at).toISOString().replace("T", " ").slice(0, 19)}
                    </td>
                    <td><SeverityBadge severity={ev.severity} /></td>
                    <td className="mono" style={{ fontWeight: 500 }}>{ev.event_type}</td>
                    <td>{ev.event_category}</td>
                    <td>{ev.actor || "—"}</td>
                    <td className="mono">{ev.source_ip || "—"}</td>
                    <td>{ev.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              padding: "12px 16px",
              borderTop: "1px solid var(--border)",
              fontSize: "0.82rem",
            }}
          >
            <span>
              Page {data.page} of {data.total_pages} ({data.total} total events)
            </span>
            <div style={{ display: "flex", gap: 8 }}>
              <button
                type="button"
                className="btn"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
              >
                Previous
              </button>
              <button
                type="button"
                className="btn"
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {selectedEvent && (
        <div
          role="dialog"
          aria-label="Event Detail Drawer"
          style={{
            position: "fixed",
            top: 0,
            right: 0,
            bottom: 0,
            width: "min(480px, 100vw)",
            background: "var(--surface)",
            borderLeft: "1px solid var(--border)",
            boxShadow: "var(--shadow-md)",
            padding: 20,
            overflowY: "auto",
            zIndex: 90,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
            <h3 style={{ margin: 0 }}>Event Detail</h3>
            <button type="button" className="btn" onClick={() => setSelectedEvent(null)}>
              <X size={16} />
            </button>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 10, fontSize: "0.85rem" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span className="mono">{selectedEvent.id}</span>
              <button
                type="button"
                className="btn"
                style={{ padding: "3px 8px", fontSize: "0.75rem" }}
                onClick={() => copyId(selectedEvent.id)}
              >
                <Copy size={12} /> {copiedId === selectedEvent.id ? "Copied" : "Copy ID"}
              </button>
            </div>
            <div><SeverityBadge severity={selectedEvent.severity} /></div>
            <div><strong>Type:</strong> <span className="mono">{selectedEvent.event_type}</span></div>
            <div><strong>Category:</strong> {selectedEvent.event_category}</div>
            <div><strong>Source:</strong> {selectedEvent.source}</div>
            <div><strong>Actor:</strong> {selectedEvent.actor || "—"}</div>
            <div><strong>Source IP:</strong> <span className="mono">{selectedEvent.source_ip || "—"}</span></div>
            <div><strong>Occurred At:</strong> {selectedEvent.occurred_at}</div>
            <div><strong>Normalizer:</strong> v{selectedEvent.normalizer_version}</div>
            <div>
              <strong>Normalized Payload:</strong>
              <pre
                className="mono"
                style={{
                  background: "var(--surface-secondary)",
                  padding: 12,
                  borderRadius: "var(--radius-sm)",
                  overflowX: "auto",
                  fontSize: "0.78rem",
                }}
              >
                {JSON.stringify(selectedEvent.payload, null, 2)}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
