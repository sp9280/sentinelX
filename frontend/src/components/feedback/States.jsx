import { AlertCircle, Lock, Inbox } from "lucide-react";

export function LoadingSkeleton({ rows = 5 }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="skeleton" style={{ height: 36, width: "100%" }} />
      ))}
    </div>
  );
}

export function EmptyState({ title = "No records found", description, action }) {
  return (
    <div
      className="card"
      style={{
        textAlign: "center",
        padding: "40px 20px",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 10,
      }}
    >
      <Inbox size={32} style={{ color: "var(--text-secondary)" }} />
      <div style={{ fontWeight: 600 }}>{title}</div>
      {description && (
        <div style={{ fontSize: "0.875rem", color: "var(--text-secondary)", maxWidth: 420 }}>
          {description}
        </div>
      )}
      {action}
    </div>
  );
}

export function ErrorState({ message = "Failed to load data.", onRetry }) {
  return (
    <div
      className="card"
      role="alert"
      style={{
        borderColor: "var(--critical)",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 12,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 10, color: "var(--critical)" }}>
        <AlertCircle size={18} />
        <span style={{ fontSize: "0.875rem", fontWeight: 500 }}>{message}</span>
      </div>
      {onRetry && (
        <button type="button" className="btn" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

export function PermissionDeniedState({ permission }) {
  return (
    <div className="card" style={{ textAlign: "center", padding: 36 }}>
      <Lock size={28} style={{ color: "var(--text-secondary)", marginBottom: 8 }} />
      <div style={{ fontWeight: 600 }}>Access Restricted</div>
      <div style={{ fontSize: "0.875rem", color: "var(--text-secondary)", marginTop: 4 }}>
        Your role does not include the required permission ({permission}).
      </div>
    </div>
  );
}
