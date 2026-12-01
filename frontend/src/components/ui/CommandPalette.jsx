import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Search } from "lucide-react";

const COMMANDS = [
  { label: "Go to Overview Dashboard", path: "/" },
  { label: "Go to Event Explorer", path: "/events" },
  { label: "Go to Incidents Workspace", path: "/incidents" },
  { label: "Go to Detection Rules", path: "/rules" },
  { label: "Go to Asset Inventory", path: "/assets" },
  { label: "Go to Threat Intelligence", path: "/intelligence" },
  { label: "Go to Behavior Analytics", path: "/behavior" },
  { label: "Go to Reports & Analytics", path: "/reports" },
  { label: "Go to Audit Center", path: "/audit" },
  { label: "Go to Organization Settings", path: "/settings" },
];

export function CommandPalette({ open, onClose }) {
  const [query, setQuery] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    const onKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (open) onClose();
        else onClose(true);
      } else if (e.key === "Escape" && open) {
        onClose(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const filtered = COMMANDS.filter((c) =>
    c.label.toLowerCase().includes(query.trim().toLowerCase())
  );

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="SOC Command Palette"
      onClick={() => onClose(false)}
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.5)",
        display: "flex",
        alignItems: "flex-start",
        justifyContent: "center",
        paddingTop: "12vh",
        zIndex: 100,
      }}
    >
      <div
        className="card"
        onClick={(e) => e.stopPropagation()}
        style={{ width: "min(540px, 92vw)", padding: 0, overflow: "hidden" }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
            padding: "12px 16px",
            borderBottom: "1px solid var(--border)",
          }}
        >
          <Search size={16} style={{ color: "var(--text-secondary)" }} />
          <input
            autoFocus
            className="input"
            style={{ border: "none", padding: 0, outline: "none" }}
            placeholder="Type a command or destination..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <span style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>ESC</span>
        </div>
        <div style={{ maxHeight: 320, overflowY: "auto", padding: 6 }}>
          {filtered.map((cmd) => (
            <button
              key={cmd.path}
              type="button"
              onClick={() => {
                navigate(cmd.path);
                setQuery("");
                onClose(false);
              }}
              style={{
                width: "100%",
                textAlign: "left",
                padding: "10px 12px",
                background: "transparent",
                border: "none",
                borderRadius: "var(--radius-sm)",
                cursor: "pointer",
                fontSize: "0.875rem",
              }}
              onMouseEnter={(e) => (e.currentTarget.style.background = "var(--surface-secondary)")}
              onMouseLeave={(e) => (e.currentTarget.style.background = "transparent")}
            >
              {cmd.label}
            </button>
          ))}
          {filtered.length === 0 && (
            <div style={{ padding: 16, textAlign: "center", color: "var(--text-secondary)", fontSize: "0.85rem" }}>
              No matching commands
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
