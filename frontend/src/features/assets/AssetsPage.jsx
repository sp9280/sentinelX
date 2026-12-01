import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { apiRequest } from "../../core/api/client";
import { ErrorState, LoadingSkeleton } from "../../components/feedback/States";
import { SeverityBadge } from "../../components/ui/SeverityBadge";
import { StatusBadge } from "../../components/ui/StatusBadge";

export function AssetsPage() {
  const [hostname, setHostname] = useState("");
  const [ipAddress, setIpAddress] = useState("");
  const [assetType, setAssetType] = useState("server");
  const [criticality, setCriticality] = useState("medium");
  const [sourceName, setSourceName] = useState("");
  const [createdSourceKey, setCreatedSourceKey] = useState("");
  const queryClient = useQueryClient();

  const { data: assets, isLoading, error, refetch } = useQuery({
    queryKey: ["assets"],
    queryFn: () => apiRequest("/assets"),
  });

  const { data: sources } = useQuery({
    queryKey: ["ingestion-sources"],
    queryFn: () => apiRequest("/assets/sources"),
  });

  const createAsset = useMutation({
    mutationFn: () =>
      apiRequest("/assets", {
        method: "POST",
        body: { hostname, ip_address: ipAddress || null, asset_type: assetType, criticality },
      }),
    onSuccess: () => {
      setHostname("");
      setIpAddress("");
      queryClient.invalidateQueries({ queryKey: ["assets"] });
    },
  });

  const createSource = useMutation({
    mutationFn: () =>
      apiRequest("/assets/sources", {
        method: "POST",
        body: { name: sourceName, source_type: "generic_json" },
      }),
    onSuccess: (res) => {
      setSourceName("");
      setCreatedSourceKey(res.raw_source_key || "");
      queryClient.invalidateQueries({ queryKey: ["ingestion-sources"] });
    },
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <h1 style={{ margin: 0, fontSize: "1.35rem" }}>Asset Inventory & Ingestion Sources</h1>

      <form
        className="card"
        onSubmit={(e) => {
          e.preventDefault();
          createAsset.mutate();
        }}
        style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}
      >
        <input
          className="input"
          required
          style={{ maxWidth: 220 }}
          placeholder="Hostname (e.g. prod-api-02)"
          value={hostname}
          onChange={(e) => setHostname(e.target.value)}
        />
        <input
          className="input"
          style={{ maxWidth: 160 }}
          placeholder="IP Address"
          value={ipAddress}
          onChange={(e) => setIpAddress(e.target.value)}
        />
        <select className="select" style={{ maxWidth: 140 }} value={assetType} onChange={(e) => setAssetType(e.target.value)}>
          <option value="server">Server</option>
          <option value="workstation">Workstation</option>
          <option value="database">Database</option>
          <option value="application">Application</option>
          <option value="network">Network</option>
        </select>
        <select className="select" style={{ maxWidth: 140 }} value={criticality} onChange={(e) => setCriticality(e.target.value)}>
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
          <option value="critical">Critical</option>
        </select>
        <button type="submit" className="btn btn-primary" disabled={createAsset.isPending}>
          <Plus size={14} /> Register Asset
        </button>
      </form>

      <div className="card" style={{ padding: 0 }}>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Hostname</th>
                <th>Type</th>
                <th>IP Address</th>
                <th>Criticality</th>
                <th>Status</th>
                <th>Events</th>
              </tr>
            </thead>
            <tbody>
              {(assets || []).map((a) => (
                <tr key={a.id}>
                  <td style={{ fontWeight: 500 }}>{a.hostname}</td>
                  <td>{a.asset_type}</td>
                  <td className="mono">{a.ip_address || "—"}</td>
                  <td><SeverityBadge severity={a.criticality} /></td>
                  <td><StatusBadge status={a.status} /></td>
                  <td>{a.event_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <h3 style={{ margin: 0, fontSize: "1rem" }}>Authorized Ingestion Sources</h3>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createSource.mutate();
          }}
          style={{ display: "flex", gap: 10, flexWrap: "wrap" }}
        >
          <input
            className="input"
            required
            style={{ maxWidth: 260 }}
            placeholder="Source name (e.g. prod-syslog)"
            value={sourceName}
            onChange={(e) => setSourceName(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" disabled={createSource.isPending}>
            Create Source & Key
          </button>
        </form>

        {createdSourceKey && (
          <div
            style={{
              padding: 12,
              borderRadius: "var(--radius-sm)",
              background: "var(--success-soft)",
              fontSize: "0.85rem",
            }}
          >
            <strong>New X-Source-Key (copy now, shown once):</strong>{" "}
            <span className="mono">{createdSourceKey}</span>
          </div>
        )}

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {(sources || []).map((s) => (
            <span key={s.id} className="badge" style={{ background: "var(--surface-secondary)", padding: "6px 10px" }}>
              {s.name} ({s.source_type})
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
