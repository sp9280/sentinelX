import { CloudSun, Droplets, Newspaper, Wind } from "lucide-react";

export function WeatherWidget({ weather }) {
  if (!weather) return null;
  return (
    <div className="card-glass-accent" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 10 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)", textTransform: "uppercase", letterSpacing: "0.05em", fontWeight: 600 }}>
            Today&apos;s Weather
          </div>
          <div style={{ fontSize: "1.05rem", fontWeight: 700 }}>{weather.city}</div>
        </div>
        <CloudSun size={28} style={{ color: "var(--accent)" }} />
      </div>

      <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
        <span style={{ fontSize: "2.1rem", fontWeight: 800, letterSpacing: "-0.03em" }}>
          {weather.temperature_c}°C
        </span>
        <span style={{ fontSize: "0.9rem", color: "var(--text-secondary)", fontWeight: 500 }}>
          {weather.condition}
        </span>
      </div>

      <div style={{ display: "flex", gap: 16, fontSize: "0.8rem", color: "var(--text-secondary)" }}>
        <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
          <Wind size={14} /> {weather.wind_kmh} km/h
        </span>
        <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
          <Droplets size={14} /> {weather.humidity_pct}% humidity
        </span>
      </div>
    </div>
  );
}

export function TopHeadlinesWidget({ headlines = [] }) {
  return (
    <div className="card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h3 style={{ margin: 0, fontSize: "0.95rem", display: "flex", alignItems: "center", gap: 8 }}>
          <Newspaper size={16} style={{ color: "var(--accent)" }} />
          Top 10 Security &amp; Tech Headlines
        </h3>
        <span className="badge" style={{ background: "var(--accent-soft)", color: "var(--accent)" }}>
          Daily Briefing
        </span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 6, maxHeight: 300, overflowY: "auto" }}>
        {headlines.slice(0, 10).map((item) => (
          <div
            key={item.rank}
            style={{
              display: "flex",
              alignItems: "flex-start",
              gap: 10,
              padding: "7px 10px",
              borderRadius: "var(--radius-sm)",
              background: "var(--surface-secondary)",
              fontSize: "0.82rem",
            }}
          >
            <span
              className="mono"
              style={{
                fontWeight: 700,
                color: "var(--accent)",
                minWidth: 22,
              }}
            >
              #{item.rank}
            </span>
            <div style={{ flex: 1 }}>
              <div style={{ fontWeight: 500 }}>{item.title}</div>
              <div style={{ fontSize: "0.72rem", color: "var(--text-secondary)", marginTop: 2 }}>
                {item.source} · {item.category}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
