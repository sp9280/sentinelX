import { AlertOctagon, AlertTriangle, Info, ShieldAlert } from "lucide-react";

const SEVERITY_CONFIG = {
  critical: {
    label: "Critical",
    color: "var(--critical)",
    bg: "var(--critical-soft)",
    Icon: AlertOctagon,
  },
  high: {
    label: "High",
    color: "var(--high)",
    bg: "var(--high-soft)",
    Icon: ShieldAlert,
  },
  medium: {
    label: "Medium",
    color: "var(--warning)",
    bg: "var(--warning-soft)",
    Icon: AlertTriangle,
  },
  low: {
    label: "Low",
    color: "var(--info)",
    bg: "var(--info-soft)",
    Icon: Info,
  },
  informational: {
    label: "Info",
    color: "var(--text-secondary)",
    bg: "var(--surface-secondary)",
    Icon: Info,
  },
};

export function SeverityBadge({ severity = "informational" }) {
  const key = String(severity).toLowerCase();
  const cfg = SEVERITY_CONFIG[key] || SEVERITY_CONFIG.informational;
  const Icon = cfg.Icon;
  return (
    <span
      className="badge"
      style={{ color: cfg.color, backgroundColor: cfg.bg }}
      aria-label={`Severity: ${cfg.label}`}
    >
      <Icon size={12} aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}
