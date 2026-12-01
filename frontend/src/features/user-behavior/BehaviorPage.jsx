import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "../../core/api/client";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../components/feedback/States";

export function BehaviorPage() {
  const { data: anomalies, isLoading, error, refetch } = useQuery({
    queryKey: ["behavior-anomalies"],
    queryFn: () => apiRequest("/behavior/anomalies"),
  });

  const { data: baselines } = useQuery({
    queryKey: ["behavior-baselines"],
    queryFn: () => apiRequest("/behavior/baselines"),
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <h1 style={{ margin: 0, fontSize: "1.35rem" }}>User & Entity Behavior Analytics</h1>

      {!anomalies?.length ? (
        <EmptyState
          title="No behavioral anomalies detected yet"
          description="Rolling baselines learn normal source IPs and activity patterns over time."
        />
      ) : (
        <div className="card" style={{ padding: 0 }}>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Entity</th>
                  <th>Anomaly Type</th>
                  <th>Score</th>
                  <th>Observed</th>
                  <th>Expected Baseline</th>
                  <th>Explanation</th>
                </tr>
              </thead>
              <tbody>
                {anomalies.map((a) => (
                  <tr key={a.id}>
                    <td style={{ fontWeight: 500 }}>{a.entity_id}</td>
                    <td className="mono">{a.anomaly_type}</td>
                    <td>{Math.round(a.score * 100)}%</td>
                    <td className="mono">{a.observed_value}</td>
                    <td className="mono" style={{ fontSize: "0.78rem" }}>{a.expected_range}</td>
                    <td style={{ fontSize: "0.82rem" }}>{a.explanation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="card">
        <h3 style={{ marginTop: 0, fontSize: "0.95rem" }}>Active Entity Baselines ({baselines?.length || 0})</h3>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Entity</th>
                <th>Metric</th>
                <th>Samples</th>
                <th>Window</th>
              </tr>
            </thead>
            <tbody>
              {(baselines || []).map((b) => (
                <tr key={b.id}>
                  <td style={{ fontWeight: 500 }}>{b.entity_id}</td>
                  <td className="mono">{b.metric_name}</td>
                  <td>{b.sample_count}</td>
                  <td>{b.window_days} days</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
