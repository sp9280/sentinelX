import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { apiRequest } from "../../core/api/client";
import { ErrorState, LoadingSkeleton } from "../../components/feedback/States";
import { StatusBadge } from "../../components/ui/StatusBadge";

export function IntelligencePage() {
  const [indicatorType, setIndicatorType] = useState("ip");
  const [value, setValue] = useState("");
  const [confidence, setConfidence] = useState(80);
  const [formError, setFormError] = useState("");
  const queryClient = useQueryClient();

  const { data: indicators, isLoading, error, refetch } = useQuery({
    queryKey: ["indicators"],
    queryFn: () => apiRequest("/intelligence/indicators"),
  });

  const { data: matches } = useQuery({
    queryKey: ["indicator-matches"],
    queryFn: () => apiRequest("/intelligence/matches"),
  });

  const createIoc = useMutation({
    mutationFn: () =>
      apiRequest("/intelligence/indicators", {
        method: "POST",
        body: { indicator_type: indicatorType, value, confidence: Number(confidence) },
      }),
    onSuccess: () => {
      setValue("");
      setFormError("");
      queryClient.invalidateQueries({ queryKey: ["indicators"] });
    },
    onError: (err) => setFormError(err.message),
  });

  const updateStatus = useMutation({
    mutationFn: ({ id, status }) =>
      apiRequest(`/intelligence/indicators/${id}`, { method: "PATCH", body: { status } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["indicators"] }),
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <h1 style={{ margin: 0, fontSize: "1.35rem" }}>Threat Intelligence (IOCs)</h1>

      <form
        className="card"
        onSubmit={(e) => {
          e.preventDefault();
          createIoc.mutate();
        }}
        style={{ display: "flex", flexDirection: "column", gap: 10 }}
      >
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
          <select className="select" style={{ maxWidth: 130 }} value={indicatorType} onChange={(e) => setIndicatorType(e.target.value)}>
            <option value="ip">IP</option>
            <option value="domain">Domain</option>
            <option value="url">URL</option>
            <option value="hash">File Hash</option>
          </select>
          <input
            className="input"
            required
            style={{ maxWidth: 300 }}
            placeholder="Indicator value (e.g. 192.0.2.99)"
            value={value}
            onChange={(e) => setValue(e.target.value)}
          />
          <input
            className="input"
            type="number"
            min={0}
            max={100}
            style={{ maxWidth: 110 }}
            value={confidence}
            onChange={(e) => setConfidence(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" disabled={createIoc.isPending}>
            <Plus size={14} /> Add Indicator
          </button>
        </div>
        {formError && <div style={{ color: "var(--critical)", fontSize: "0.85rem" }}>{formError}</div>}
      </form>

      <div className="card" style={{ padding: 0 }}>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Type</th>
                <th>Value</th>
                <th>Source</th>
                <th>Confidence</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {(indicators || []).map((i) => (
                <tr key={i.id}>
                  <td style={{ textTransform: "uppercase", fontWeight: 600 }}>{i.indicator_type}</td>
                  <td className="mono">{i.value}</td>
                  <td>{i.source_name}</td>
                  <td>{i.confidence}%</td>
                  <td><StatusBadge status={i.status} /></td>
                  <td>
                    <div style={{ display: "flex", gap: 6 }}>
                      <button
                        type="button"
                        className="btn"
                        style={{ padding: "3px 8px", fontSize: "0.75rem" }}
                        onClick={() => updateStatus.mutate({ id: i.id, status: "TRUSTED" })}
                      >
                        Mark Trusted
                      </button>
                      <button
                        type="button"
                        className="btn"
                        style={{ padding: "3px 8px", fontSize: "0.75rem" }}
                        onClick={() => updateStatus.mutate({ id: i.id, status: "EXPIRED" })}
                      >
                        Expire
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0, fontSize: "0.95rem" }}>Recent IOC Matches ({matches?.length || 0})</h3>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Matched Field</th>
                <th>Value</th>
                <th>Event ID</th>
                <th>Matched At</th>
              </tr>
            </thead>
            <tbody>
              {(matches || []).slice(0, 15).map((m) => (
                <tr key={m.id}>
                  <td className="mono">{m.matched_field}</td>
                  <td className="mono">{m.matched_value}</td>
                  <td className="mono" style={{ fontSize: "0.75rem" }}>{m.event_id}</td>
                  <td>{new Date(m.matched_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
