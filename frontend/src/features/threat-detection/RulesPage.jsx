import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Play } from "lucide-react";
import { apiRequest } from "../../core/api/client";
import { ErrorState, LoadingSkeleton } from "../../components/feedback/States";
import { SeverityBadge } from "../../components/ui/SeverityBadge";
import { StatusBadge } from "../../components/ui/StatusBadge";

const DEFAULT_JSON = JSON.stringify(
  {
    event_type: "authentication.failure",
    group_by: ["source_ip", "actor"],
    threshold: 5,
    window_seconds: 300,
  },
  null,
  2
);

export function RulesPage() {
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [severity, setSeverity] = useState("high");
  const [conditionsText, setConditionsText] = useState(DEFAULT_JSON);
  const [formError, setFormError] = useState("");
  const [testResult, setTestResult] = useState(null);
  const queryClient = useQueryClient();

  const { data: rules, isLoading, error, refetch } = useQuery({
    queryKey: ["rules"],
    queryFn: () => apiRequest("/detection/rules"),
  });

  const createMutation = useMutation({
    mutationFn: (payload) =>
      apiRequest("/detection/rules", { method: "POST", body: payload }),
    onSuccess: () => {
      setShowForm(false);
      setName("");
      setFormError("");
      queryClient.invalidateQueries({ queryKey: ["rules"] });
    },
    onError: (err) => setFormError(err.message),
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, enabled }) =>
      apiRequest(`/detection/rules/${id}/${enabled ? "disable" : "enable"}`, {
        method: "POST",
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["rules"] }),
  });

  const testMutation = useMutation({
    mutationFn: (id) =>
      apiRequest(`/detection/rules/${id}/test`, {
        method: "POST",
        body: {
          sample_events: [
            {
              event_type: "authentication.failure",
              event_category: "authentication",
              severity: "medium",
              source_ip: "192.0.2.99",
              actor: "admin-breakglass",
            },
            {
              event_type: "privilege.change",
              event_category: "system",
              severity: "high",
              source_ip: "192.0.2.10",
              actor: "alice.ops",
            },
          ],
        },
      }),
    onSuccess: (res) => setTestResult(res),
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h1 style={{ margin: 0, fontSize: "1.35rem" }}>Detection Rules</h1>
        <button type="button" className="btn btn-primary" onClick={() => setShowForm((v) => !v)}>
          <Plus size={15} /> New Rule
        </button>
      </div>

      {showForm && (
        <form
          className="card"
          onSubmit={(e) => {
            e.preventDefault();
            setFormError("");
            try {
              const parsed = JSON.parse(conditionsText);
              createMutation.mutate({
                name,
                severity,
                conditions: parsed,
                enabled: true,
              });
            } catch {
              setFormError("Conditions must be valid JSON.");
            }
          }}
          style={{ display: "flex", flexDirection: "column", gap: 12 }}
        >
          <h3 style={{ margin: 0, fontSize: "1rem" }}>Create Declarative Detection Rule</h3>
          {formError && <div style={{ color: "var(--critical)", fontSize: "0.85rem" }}>{formError}</div>}
          <div className="grid-2">
            <input
              className="input"
              required
              placeholder="Rule name"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <select
              className="select"
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>
          </div>
          <textarea
            className="textarea mono"
            rows={7}
            value={conditionsText}
            onChange={(e) => setConditionsText(e.target.value)}
          />
          <div style={{ display: "flex", gap: 8 }}>
            <button type="submit" className="btn btn-primary" disabled={createMutation.isPending}>
              Save & Enable Rule
            </button>
            <button type="button" className="btn" onClick={() => setShowForm(false)}>
              Cancel
            </button>
          </div>
        </form>
      )}

      {testResult && (
        <div className="card" style={{ borderColor: "var(--accent)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <strong>
              Sample Test Result: {testResult.matched_count} / {testResult.total_tested} sample events matched
            </strong>
            <button type="button" className="btn" onClick={() => setTestResult(null)}>
              Dismiss
            </button>
          </div>
        </div>
      )}

      <div className="card" style={{ padding: 0 }}>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Rule Name</th>
                <th>Severity</th>
                <th>Status</th>
                <th>Version</th>
                <th>Matches</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {(rules || []).map((r) => (
                <tr key={r.id}>
                  <td>
                    <div style={{ fontWeight: 500 }}>{r.name}</div>
                    <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
                      {r.description}
                    </div>
                  </td>
                  <td><SeverityBadge severity={r.severity} /></td>
                  <td><StatusBadge status={r.status} /></td>
                  <td className="mono">v{r.version}</td>
                  <td>{r.match_count}</td>
                  <td>
                    <div style={{ display: "flex", gap: 6 }}>
                      <button
                        type="button"
                        className="btn"
                        style={{ padding: "4px 10px", fontSize: "0.78rem" }}
                        onClick={() => testMutation.mutate(r.id)}
                      >
                        <Play size={12} /> Test
                      </button>
                      <button
                        type="button"
                        className="btn"
                        style={{ padding: "4px 10px", fontSize: "0.78rem" }}
                        onClick={() => toggleMutation.mutate({ id: r.id, enabled: r.enabled })}
                      >
                        {r.enabled ? "Disable" : "Enable"}
                      </button>
                    </div>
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
