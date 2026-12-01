import { motion } from "motion/react";

/**
 * SVG semi-circular speedometer gauge with color-coded arc zones and animated needle.
 */
export function SpeedometerGauge({
  label,
  value = 0,
  max = 100,
  unit = "%",
  subtitle,
  invertRisk = false,
}) {
  const clamped = Math.max(0, Math.min(max, Number(value) || 0));
  const ratio = max > 0 ? clamped / max : 0;
  const angleDeg = -90 + ratio * 180;

  let zoneColor = "var(--success)";
  if (invertRisk) {
    if (ratio >= 0.75) zoneColor = "var(--critical)";
    else if (ratio >= 0.45) zoneColor = "var(--warning)";
    else if (ratio >= 0.2) zoneColor = "var(--info)";
  } else {
    if (ratio < 0.4) zoneColor = "var(--critical)";
    else if (ratio < 0.7) zoneColor = "var(--warning)";
    else zoneColor = "var(--success)";
  }

  return (
    <div
      className="card"
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        textAlign: "center",
        padding: "16px 14px",
        gap: 4,
      }}
    >
      <div style={{ fontSize: "0.78rem", fontWeight: 600, color: "var(--text-secondary)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
        {label}
      </div>

      <svg viewBox="0 0 180 105" width="170" height="100" aria-label={`${label}: ${clamped}${unit}`}>
        {/* Background track */}
        <path
          d="M 20 90 A 70 70 0 0 1 160 90"
          fill="none"
          stroke="var(--border)"
          strokeWidth="14"
          strokeLinecap="round"
        />
        {/* Colored progress arc */}
        <path
          d="M 20 90 A 70 70 0 0 1 160 90"
          fill="none"
          stroke={zoneColor}
          strokeWidth="14"
          strokeLinecap="round"
          strokeDasharray={`${Math.round(ratio * 220)} 220`}
        />
        {/* Animated Needle */}
        <motion.g
          initial={{ rotate: -90 }}
          animate={{ rotate: angleDeg }}
          transition={{ type: "spring", stiffness: 120, damping: 16 }}
          style={{ transformOrigin: "90px 90px" }}
        >
          <line
            x1="90"
            y1="90"
            x2="90"
            y2="32"
            stroke="var(--text-primary)"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <circle cx="90" cy="90" r="6" fill={zoneColor} stroke="var(--surface-solid, #fff)" strokeWidth="2" />
        </motion.g>
      </svg>

      <div style={{ fontSize: "1.45rem", fontWeight: 700, color: zoneColor, marginTop: -8 }}>
        {Math.round(clamped * 10) / 10}
        <span style={{ fontSize: "0.85rem", fontWeight: 500, marginLeft: 2 }}>{unit}</span>
      </div>
      {subtitle && (
        <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>{subtitle}</div>
      )}
    </div>
  );
}
