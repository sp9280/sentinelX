import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Activity, AlertTriangle, Server, Shield, ShieldAlert } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../../core/api/client";
import { ErrorState, LoadingSkeleton } from "../../components/feedback/States";
import { StatCard } from "../../components/ui/StatCard";
import { SeverityBadge } from "../../components/ui/SeverityBadge";
import { StatusBadge } from "../../components/ui/StatusBadge";

export function OverviewPage() {
  const [hours, setHours] = useState(24);

  const { data: overview, isLoading, error, refetch } = useQuery({
    queryKey: ["analytics-overview", hours],
    queryFn: () => apiRequest(`/analytics/overview?hours=${hours}`),
  });

  const { data: trends } = useQuery({
    queryKey: ["analytics-trends", hours],
    queryFn: () => apiRequest(`/analytics/events?hours=${hours}`),
  });

  const { data: incidents } = useQuery({
    queryKey: ["incidents"],
    queryFn: () => apiRequest("/incidents"),
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  const sevChartData = Object.entries(overview?.events_by_severity || {}).map(([name, count]) => ({
    name,
    count,
  }));

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: "1.35rem" }}>Security Operations Overview</h1>
          <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
            Window: Last {hours} hours (UTC)
          </div>
        </div>
        <div style={{ display: "flex", gap: 6 }}>
          {[24, 168, 720].map((h) => (
            <button
              key={h}
              type="button"
              className={`btn ${hours === h ? "btn-primary" : ""}`}
              onClick={() => setHours(h)}
            >
              {h === 24 ? "24h" : h === 168 ? "7d" : "30d"}
            </button>
          ))}
        </div>
      </div>

      <div className="kpi-grid">
        <StatCard
          title="Security Events"
          value={overview.total_events}
          subtitle={`Last ${hours}h ingested`}
          icon={Activity}
        />
        <StatCard
          title="Active Incidents"
          value={overview.active_incidents}
          subtitle={`${overview.high_priority_incidents} high/critical`}
          icon={ShieldAlert}
          accentColor="var(--critical)"
        />
        <StatCard
          title="Active Assets"
          value={`${overview.active_assets} / ${overview.total_assets}`}
          subtitle="Monitored infrastructure"
          icon={Server}
          accentColor="var(--success)"
        />
        <StatCard
          title="Enabled Rules & IOCs"
          value={`${overview.enabled_rules} / ${overview.ioc_count}`}
          subtitle={`${overview.ioc_matches} IOC matches`}
          icon={Shield}
        />
        <StatCard
          title="MTTA / MTTR"
          value={`${overview.mtta_seconds}s / ${overview.mttr_seconds}s`}
          subtitle={`${overview.anomaly_count} behavior anomalies`}
          icon={AlertTriangle}
          accentColor="var(--warning)"
        />
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0, fontSize: "0.95rem" }}>Event Volume Over Time (UTC)</h3>
          <div style={{ height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trends?.series || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="bucket" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                <YAxis tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="total"
                  stroke="var(--accent)"
                  fill="var(--accent-soft)"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0, fontSize: "0.95rem" }}>Events by Severity</h3>
          <div style={{ height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sevChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                <YAxis tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                <Tooltip />
                <Bar dataKey="count" fill="var(--accent)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0, fontSize: "0.95rem" }}>Recent Incidents</h3>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Title</th>
                <th>Severity</th>
                <th>Status</th>
                <th>Alerts</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {(incidents || []).slice(0, 6).map((inc) => (
                <tr key={inc.id}>
                  <td style={{ fontWeight: 500 }}>{inc.title}</td>
                  <td><SeverityBadge severity={inc.severity} /></td>
                  <td><StatusBadge status={inc.status} /></td>
                  <td>{inc.alert_count}</td>
                  <td style={{ color: "var(--text-secondary)" }}>
                    {new Date(inc.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
              {(!incidents || incidents.length === 0) && (
                <tr>
                  <td colSpan={5} style={{ textAlign: "center", color: "var(--text-secondary)" }}>
                    No incidents recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
