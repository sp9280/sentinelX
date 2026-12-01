import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Activity, AlertTriangle, Server, Shield, ShieldAlert } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../../core/api/client";
import { ErrorState, LoadingSkeleton } from "../../components/feedback/States";
import { SpeedometerGauge } from "../../components/charts/SpeedometerGauge";
import { TopHeadlinesWidget, WeatherWidget } from "../../components/ui/BriefingWidgets";
import { StatCard } from "../../components/ui/StatCard";
import { SeverityBadge } from "../../components/ui/SeverityBadge";
import { StatusBadge } from "../../components/ui/StatusBadge";

const CATEGORY_COLORS = ["#2563eb", "#0ea5e9", "#8b5cf6", "#f59e0b", "#10b981", "#ef4444"];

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

  const { data: assetAnalytics } = useQuery({
    queryKey: ["analytics-assets"],
    queryFn: () => apiRequest("/analytics/assets"),
  });

  const { data: incidents } = useQuery({
    queryKey: ["incidents"],
    queryFn: () => apiRequest("/incidents"),
  });

  const { data: anomalies } = useQuery({
    queryKey: ["behavior-anomalies"],
    queryFn: () => apiRequest("/behavior/anomalies"),
  });

  const { data: briefing } = useQuery({
    queryKey: ["daily-briefing"],
    queryFn: () => apiRequest("/analytics/briefing"),
    staleTime: 300_000,
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  const sevChartData = Object.entries(overview?.events_by_severity || {}).map(([name, count]) => ({
    name,
    count,
  }));

  const catChartData = Object.entries(overview?.events_by_category || {}).map(([name, value]) => ({
    name,
    value,
  }));

  const totalIncidents = overview.total_incidents || 0;
  const resolvedCount = Math.max(0, totalIncidents - (overview.active_incidents || 0));
  const resolutionRate = totalIncidents > 0 ? (resolvedCount / totalIncidents) * 100 : 100;

  const totalAssets = overview.total_assets || 0;
  const assetHealth = totalAssets > 0 ? (overview.active_assets / totalAssets) * 100 : 100;

  const riskScore = Math.min(
    100,
    overview.high_priority_incidents * 25 +
      overview.active_incidents * 10 +
      overview.ioc_matches * 4 +
      overview.anomaly_count * 8
  );

  const detectionCoverage = Math.min(100, (overview.enabled_rules || 0) * 25);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: "1.4rem" }}>Security Operations Command Overview</h1>
          <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
            Window: Last {hours} hours (UTC) · Glassmorphic Telemetry &amp; Daily Briefing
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

      {/* Speedometer Overview Gauges */}
      <div className="kpi-grid">
        <SpeedometerGauge
          label="Threat Risk Index"
          value={riskScore}
          max={100}
          unit=" pts"
          invertRisk
          subtitle={`${overview.high_priority_incidents} high/critical active`}
        />
        <SpeedometerGauge
          label="Asset Health"
          value={assetHealth}
          max={100}
          unit="%"
          subtitle={`${overview.active_assets} of ${overview.total_assets} active`}
        />
        <SpeedometerGauge
          label="Incident Resolution"
          value={resolutionRate}
          max={100}
          unit="%"
          subtitle={`${resolvedCount} of ${totalIncidents} resolved`}
        />
        <SpeedometerGauge
          label="Rule Coverage"
          value={detectionCoverage}
          max={100}
          unit="%"
          subtitle={`${overview.enabled_rules} active detection rules`}
        />
      </div>

      {/* All-Data KPI Strip */}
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
          subtitle={`${overview.total_incidents} total incidents`}
          icon={ShieldAlert}
          accentColor="var(--critical)"
        />
        <StatCard
          title="Threat Intel (IOCs)"
          value={overview.ioc_count}
          subtitle={`${overview.ioc_matches} telemetry matches`}
          icon={Shield}
          accentColor="var(--info)"
        />
        <StatCard
          title="MTTA / MTTR"
          value={`${overview.mtta_seconds}s / ${overview.mttr_seconds}s`}
          subtitle={`${overview.anomaly_count} behavior anomalies`}
          icon={AlertTriangle}
          accentColor="var(--warning)"
        />
      </div>

      {/* Weather + Top 10 Headlines Briefing */}
      <div className="grid-2" style={{ alignItems: "stretch" }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <WeatherWidget weather={briefing?.weather} />
          <div className="card" style={{ flex: 1 }}>
            <h3 style={{ marginTop: 0, fontSize: "0.95rem" }}>Events by Category</h3>
            <div style={{ height: 210 }}>
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={catChartData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={45}
                    outerRadius={78}
                    paddingAngle={3}
                  >
                    {catChartData.map((_, idx) => (
                      <Cell key={idx} fill={CATEGORY_COLORS[idx % CATEGORY_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
        <TopHeadlinesWidget headlines={briefing?.headlines || []} />
      </div>

      {/* Event Volume & Severity Charts */}
      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0, fontSize: "0.95rem" }}>Event Volume Over Time (UTC)</h3>
          <div style={{ height: 230 }}>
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
          <div style={{ height: 230 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sevChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                <YAxis tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                <Tooltip />
                <Bar dataKey="count" fill="var(--accent)" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Bottom Tables: Recent Incidents + Top Noisy Assets & Behavior Anomalies */}
      <div className="grid-2">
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
                </tr>
              </thead>
              <tbody>
                {(incidents || []).slice(0, 5).map((inc) => (
                  <tr key={inc.id}>
                    <td style={{ fontWeight: 500 }}>{inc.title}</td>
                    <td><SeverityBadge severity={inc.severity} /></td>
                    <td><StatusBadge status={inc.status} /></td>
                    <td>{inc.alert_count}</td>
                  </tr>
                ))}
                {(!incidents || incidents.length === 0) && (
                  <tr>
                    <td colSpan={4} style={{ textAlign: "center", color: "var(--text-secondary)" }}>
                      No incidents recorded yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div>
            <h3 style={{ marginTop: 0, fontSize: "0.95rem", display: "flex", alignItems: "center", gap: 6 }}>
              <Server size={15} style={{ color: "var(--accent)" }} /> Top Noisy Assets
            </h3>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Hostname</th>
                    <th>Events</th>
                  </tr>
                </thead>
                <tbody>
                  {(assetAnalytics?.top_noisy_assets || []).slice(0, 4).map((a) => (
                    <tr key={a.asset_id}>
                      <td className="mono">{a.hostname}</td>
                      <td>{a.event_count}</td>
                    </tr>
                  ))}
                  {!(assetAnalytics?.top_noisy_assets || []).length && (
                    <tr>
                      <td colSpan={2} style={{ color: "var(--text-secondary)" }}>No asset telemetry yet.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div>
            <h4 style={{ margin: "0 0 6px", fontSize: "0.88rem" }}>
              Latest Behavior Anomalies ({anomalies?.length || 0})
            </h4>
            {(anomalies || []).slice(0, 2).map((an) => (
              <div
                key={an.id}
                style={{
                  fontSize: "0.8rem",
                  padding: "6px 10px",
                  borderRadius: "var(--radius-sm)",
                  background: "var(--surface-secondary)",
                  marginBottom: 6,
                }}
              >
                <strong>{an.entity_id}</strong>: {an.explanation}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
