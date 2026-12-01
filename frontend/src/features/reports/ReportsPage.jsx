import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FilePlus } from "lucide-react";
import { apiRequest } from "../../core/api/client";
import { ErrorState, LoadingSkeleton } from "../../components/feedback/States";

export function ReportsPage() {
  const [reportType, setReportType] = useState("incident_summary");
  const queryClient = useQueryClient();

  const { data: reports, isLoading, error, refetch } = useQuery({
    queryKey: ["reports"],
    queryFn: () => apiRequest("/reports"),
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      apiRequest("/reports", {
        method: "POST",
        body: { report_type: reportType, report_format: "csv" },
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["reports"] }),
  });

  const handleDownload = async (id, reportName) => {
    const res = await apiRequest(`/reports/${id}/download`, { rawResponse: true });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${reportName}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (error) return <ErrorState message={error.message} onRetry={refetch} />;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <h1 style={{ margin: 0, fontSize: "1.35rem" }}>Reports & Exports</h1>

      <div className="card" style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
        <select
          className="select"
          style={{ maxWidth: 240 }}
          value={reportType}
          onChange={(e) => setReportType(e.target.value)}
        >
          <option value="incident_summary">Incident Summary (CSV)</option>
          <option value="event_trend">Security Events Export (CSV)</option>
          <option value="asset_activity">Asset Inventory Report (CSV)</option>
          <option value="audit_activity">Audit Activity Report (CSV)</option>
        </select>
        <button
          type="button"
          className="btn btn-primary"
          disabled={generateMutation.isPending}
          onClick={() => generateMutation.mutate()}
        >
          <FilePlus size={15} /> {generateMutation.isPending ? "Generating..." : "Generate Report"}
        </button>
      </div>

      <div className="card" style={{ padding: 0 }}>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Report Type</th>
                <th>Format</th>
                <th>Status</th>
                <th>Created</th>
                <th>Download</th>
              </tr>
            </thead>
            <tbody>
              {(reports || []).map((r) => (
                <tr key={r.id}>
                  <td style={{ fontWeight: 500 }}>{r.report_type.replaceAll("_", " ")}</td>
                  <td style={{ textTransform: "uppercase" }}>{r.report_format}</td>
                  <td>{r.status}</td>
                  <td>{new Date(r.created_at).toLocaleString()}</td>
                  <td>
                    <button
                      type="button"
                      className="btn"
                      style={{ padding: "4px 10px", fontSize: "0.78rem" }}
                      onClick={() => handleDownload(r.id, r.report_type)}
                    >
                      <Download size={13} /> CSV
                    </button>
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
