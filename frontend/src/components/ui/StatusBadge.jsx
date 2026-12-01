const STATUS_COLORS = {
  NEW: { color: "var(--critical)", bg: "var(--critical-soft)" },
  OPEN: { color: "var(--high)", bg: "var(--high-soft)" },
  INVESTIGATING: { color: "var(--warning)", bg: "var(--warning-soft)" },
  CONTAINED: { color: "var(--info)", bg: "var(--info-soft)" },
  RESOLVED: { color: "var(--success)", bg: "var(--success-soft)" },
  CLOSED: { color: "var(--text-secondary)", bg: "var(--surface-secondary)" },
  FALSE_POSITIVE: { color: "var(--text-secondary)", bg: "var(--surface-secondary)" },
  ACTIVE: { color: "var(--success)", bg: "var(--success-soft)" },
  ENABLED: { color: "var(--success)", bg: "var(--success-soft)" },
  REGISTERED: { color: "var(--info)", bg: "var(--info-soft)" },
  TESTED: { color: "var(--info)", bg: "var(--info-soft)" },
  DRAFT: { color: "var(--text-secondary)", bg: "var(--surface-secondary)" },
  DISABLED: { color: "var(--text-secondary)", bg: "var(--surface-secondary)" },
  STALE: { color: "var(--warning)", bg: "var(--warning-soft)" },
  INACTIVE: { color: "var(--critical)", bg: "var(--critical-soft)" },
  SUSPICIOUS: { color: "var(--warning)", bg: "var(--warning-soft)" },
  CONFIRMED: { color: "var(--critical)", bg: "var(--critical-soft)" },
  TRUSTED: { color: "var(--success)", bg: "var(--success-soft)" },
  EXPIRED: { color: "var(--text-secondary)", bg: "var(--surface-secondary)" },
};

export function StatusBadge({ status }) {
  const key = String(status || "").toUpperCase();
  const style = STATUS_COLORS[key] || {
    color: "var(--text-secondary)",
    bg: "var(--surface-secondary)",
  };
  return (
    <span className="badge" style={{ color: style.color, backgroundColor: style.bg }}>
      {key.replaceAll("_", " ")}
    </span>
  );
}
