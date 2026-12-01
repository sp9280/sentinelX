import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Bell,
  FileBarChart,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Monitor,
  Search,
  Server,
  Settings,
  Shield,
  ShieldAlert,
  Sliders,
  Sun,
  UserCheck,
} from "lucide-react";
import { apiRequest } from "../../core/api/client";
import { useAuthStore } from "../../core/auth/useAuthStore";
import { useThemeStore } from "../../core/theme/useThemeStore";
import { useWebSocketStream } from "../../core/websocket/useWebSocketStream";
import { CommandPalette } from "../ui/CommandPalette";

const NAV_ITEMS = [
  { label: "Overview", to: "/", icon: LayoutDashboard },
  { label: "Events", to: "/events", icon: Activity },
  { label: "Incidents", to: "/incidents", icon: ShieldAlert },
  { label: "Detection Rules", to: "/rules", icon: Sliders },
  { label: "Assets", to: "/assets", icon: Server },
  { label: "Intelligence", to: "/intelligence", icon: Shield },
  { label: "Behavior", to: "/behavior", icon: UserCheck },
  { label: "Reports", to: "/reports", icon: FileBarChart },
  { label: "Audit", to: "/audit", icon: History },
  { label: "Settings", to: "/settings", icon: Settings },
];

export function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const navigate = useNavigate();
  const { user, organization, clearSession } = useAuthStore();
  const { mode, setMode } = useThemeStore();

  useWebSocketStream("events", ["events", "analytics-overview"]);
  useWebSocketStream("incidents", ["incidents", "analytics-overview", "notifications"]);

  const { data: notifData } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiRequest("/notifications"),
    refetchInterval: 30_000,
  });

  const handleLogout = async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST", body: {} });
    } catch {
      // ignore
    }
    clearSession();
    navigate("/login");
  };

  const nextTheme = () => {
    if (mode === "system") setMode("light");
    else if (mode === "light") setMode("dark");
    else setMode("system");
  };

  const ThemeIcon = mode === "dark" ? Moon : mode === "light" ? Sun : Monitor;

  return (
    <div style={{ display: "flex", minHeight: "100vh", background: "var(--bg)" }}>
      <aside
        aria-label="Primary Navigation"
        style={{
          width: sidebarOpen ? 232 : 68,
          background: "var(--surface)",
          backdropFilter: "blur(18px) saturate(160%)",
          WebkitBackdropFilter: "blur(18px) saturate(160%)",
          borderRight: "1px solid var(--glass-border, var(--border))",
          display: "flex",
          flexDirection: "column",
          transition: "width 0.18s ease",
          flexShrink: 0,
        }}
      >
        <div
          style={{
            height: 58,
            display: "flex",
            alignItems: "center",
            justifyContent: sidebarOpen ? "space-between" : "center",
            padding: "0 14px",
            borderBottom: "1px solid var(--border)",
          }}
        >
          {sidebarOpen && (
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700 }}>
              <Shield size={20} style={{ color: "var(--accent)" }} />
              <span>SentinelX</span>
            </div>
          )}
          <button
            type="button"
            className="btn"
            style={{ padding: 6 }}
            aria-label="Toggle sidebar"
            onClick={() => setSidebarOpen((v) => !v)}
          >
            <Menu size={16} />
          </button>
        </div>

        <nav style={{ padding: 10, display: "flex", flexDirection: "column", gap: 4, flex: 1 }}>
          {NAV_ITEMS.map(({ label, to, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                gap: 10,
                padding: "9px 12px",
                borderRadius: "var(--radius-sm)",
                fontSize: "0.875rem",
                fontWeight: isActive ? 600 : 500,
                color: isActive ? "var(--accent)" : "var(--text-primary)",
                background: isActive ? "var(--accent-soft)" : "transparent",
                justifyContent: sidebarOpen ? "flex-start" : "center",
              })}
            >
              <Icon size={17} aria-hidden="true" />
              {sidebarOpen && <span>{label}</span>}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0 }}>
        <header
          style={{
            height: 58,
            background: "var(--surface)",
            backdropFilter: "blur(18px) saturate(160%)",
            WebkitBackdropFilter: "blur(18px) saturate(160%)",
            borderBottom: "1px solid var(--glass-border, var(--border))",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "0 20px",
            gap: 12,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <span
              className="badge"
              style={{
                background: "var(--surface-secondary)",
                color: "var(--text-primary)",
                padding: "4px 10px",
              }}
            >
              {organization?.name || "Organization"}
            </span>
            <button
              type="button"
              className="btn"
              onClick={() => setPaletteOpen(true)}
              style={{ color: "var(--text-secondary)", fontSize: "0.8rem" }}
            >
              <Search size={14} />
              <span>Quick Jump</span>
              <kbd style={{ fontSize: "0.7rem", opacity: 0.7 }}>Ctrl+K</kbd>
            </button>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <button
              type="button"
              className="btn"
              onClick={nextTheme}
              title={`Theme: ${mode} (click to cycle)`}
              aria-label={`Theme mode: ${mode}`}
            >
              <ThemeIcon size={15} />
              <span style={{ textTransform: "capitalize", fontSize: "0.8rem" }}>{mode}</span>
            </button>

            <button
              type="button"
              className="btn"
              onClick={() => navigate("/notifications")}
              aria-label="Notifications"
              style={{ position: "relative" }}
            >
              <Bell size={15} />
              {(notifData?.unread_count || 0) > 0 && (
                <span
                  style={{
                    background: "var(--critical)",
                    color: "#fff",
                    borderRadius: "999px",
                    fontSize: "0.68rem",
                    padding: "1px 6px",
                    fontWeight: 700,
                  }}
                >
                  {notifData.unread_count}
                </span>
              )}
            </button>

            <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)", padding: "0 6px" }}>
              {user?.full_name || user?.email}
            </div>

            <button type="button" className="btn" onClick={handleLogout} aria-label="Sign out">
              <LogOut size={15} />
            </button>
          </div>
        </header>

        <main style={{ padding: 20, flex: 1, maxWidth: 1440, width: "100%", margin: "0 auto" }}>
          <Outlet />
        </main>
      </div>

      <CommandPalette
        open={paletteOpen}
        onClose={(val) => setPaletteOpen(typeof val === "boolean" ? val : false)}
      />
    </div>
  );
}
