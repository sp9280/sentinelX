import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Shield } from "lucide-react";
import { apiRequest } from "../../core/api/client";
import { useAuthStore } from "../../core/auth/useAuthStore";

export function LoginPage() {
  const [email, setEmail] = useState("owner@sentinelx.example.com");
  const [password, setPassword] = useState("SentinelX!2026");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();
  const setSession = useAuthStore((s) => s.setSession);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const data = await apiRequest("/auth/login", {
        method: "POST",
        body: { email, password },
      });
      setSession({
        accessToken: data.access_token,
        user: data.user,
        organization: data.organization,
        permissions: data.permissions,
      });
      navigate("/");
    } catch (err) {
      setError(err.message || "Sign in failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 20,
        background: "var(--bg)",
      }}
    >
      <div className="card" style={{ width: "min(420px, 100%)", padding: 28 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
          <Shield size={24} style={{ color: "var(--accent)" }} />
          <h1 style={{ margin: 0, fontSize: "1.35rem" }}>SentinelX SOC</h1>
        </div>
        <p style={{ margin: "0 0 20px", fontSize: "0.875rem", color: "var(--text-secondary)" }}>
          Sign in to monitor authorized infrastructure and investigate security incidents.
        </p>

        {error && (
          <div
            role="alert"
            style={{
              padding: "10px 12px",
              borderRadius: "var(--radius-sm)",
              background: "var(--critical-soft)",
              color: "var(--critical)",
              fontSize: "0.85rem",
              marginBottom: 14,
            }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div>
            <label htmlFor="email" style={{ display: "block", fontSize: "0.82rem", marginBottom: 4 }}>
              Email
            </label>
            <input
              id="email"
              type="email"
              required
              className="input"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div>
            <label
              htmlFor="password"
              style={{ display: "block", fontSize: "0.82rem", marginBottom: 4 }}
            >
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              className="input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={loading} style={{ justifyContent: "center" }}>
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>
      </div>
    </div>
  );
}
