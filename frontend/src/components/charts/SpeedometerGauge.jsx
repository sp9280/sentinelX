import { useEffect, useId, useState } from "react";
import { motion } from "motion/react";

const TICKS = Array.from({ length: 21 }, (_, i) => {
  const angleDeg = -180 + i * 9; // -180 to 0 degrees
  const rad = (angleDeg * Math.PI) / 180;
  const isMajor = i % 5 === 0;
  const rOuter = 74;
  const rInner = isMajor ? 63 : 68;
  return {
    isMajor,
    x1: 95 + rInner * Math.cos(rad),
    y1: 95 + rInner * Math.sin(rad),
    x2: 95 + rOuter * Math.cos(rad),
    y2: 95 + rOuter * Math.sin(rad),
  };
});

/**
 * Animated SVG speedometer gauge with graduated ticks, sweeping arc,
 * spring-driven tapered needle, and count-up numeric readout.
 */
export function SpeedometerGauge({
  label,
  value = 0,
  max = 100,
  unit = "%",
  subtitle,
  invertRisk = false,
}) {
  const uid = useId().replace(/:/g, "");
  const clamped = Math.max(0, Math.min(max, Number(value) || 0));
  const ratio = max > 0 ? clamped / max : 0;
  const angleDeg = -90 + ratio * 180;

  const [displayValue, setDisplayValue] = useState(0);

  useEffect(() => {
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    if (prefersReduced) {
      setDisplayValue(clamped);
      return;
    }

    let frameId;
    const duration = 900;
    const start = performance.now();
    const from = 0;

    const step = (now) => {
      const t = Math.min(1, (now - start) / duration);
      // Cubic ease-out
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplayValue(from + (clamped - from) * eased);
      if (t < 1) {
        frameId = requestAnimationFrame(step);
      }
    };
    frameId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frameId);
  }, [clamped]);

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
    <motion.div
      className="card"
      whileHover={{ y: -3, scale: 1.01 }}
      transition={{ duration: 0.18 }}
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        textAlign: "center",
        padding: "16px 14px",
        gap: 4,
      }}
    >
      <div
        style={{
          fontSize: "0.78rem",
          fontWeight: 600,
          color: "var(--text-secondary)",
          textTransform: "uppercase",
          letterSpacing: "0.05em",
        }}
      >
        {label}
      </div>

      <svg
        viewBox="0 0 190 112"
        width="184"
        height="108"
        aria-label={`${label}: ${clamped}${unit}`}
      >
        <defs>
          <filter id={`glow-${uid}`} x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="3" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Outer subtle track */}
        <path
          d="M 21 95 A 74 74 0 0 1 169 95"
          fill="none"
          stroke="var(--border)"
          strokeWidth="12"
          strokeLinecap="round"
          opacity="0.55"
        />

        {/* Animated sweeping progress arc */}
        <motion.path
          d="M 21 95 A 74 74 0 0 1 169 95"
          fill="none"
          stroke={zoneColor}
          strokeWidth="12"
          strokeLinecap="round"
          filter={`url(#glow-${uid})`}
          initial={{ pathLength: 0, opacity: 0.4 }}
          animate={{ pathLength: ratio, opacity: 1 }}
          transition={{ duration: 1.05, ease: [0.22, 1, 0.36, 1] }}
        />

        {/* Graduated tick marks */}
        {TICKS.map((tick, idx) => (
          <line
            key={idx}
            x1={tick.x1}
            y1={tick.y1}
            x2={tick.x2}
            y2={tick.y2}
            stroke={tick.isMajor ? "var(--text-secondary)" : "var(--border)"}
            strokeWidth={tick.isMajor ? 2 : 1}
            strokeLinecap="round"
            opacity={tick.isMajor ? 0.8 : 0.6}
          />
        ))}

        {/* Tapered Needle with spring physics */}
        <motion.g
          initial={{ rotate: -90 }}
          animate={{ rotate: angleDeg }}
          transition={{ type: "spring", stiffness: 68, damping: 11, mass: 1.15 }}
          style={{ transformOrigin: "95px 95px" }}
        >
          <polygon
            points="92,95 98,95 95,30"
            fill="var(--text-primary)"
            opacity="0.92"
          />
          <circle
            cx="95"
            cy="95"
            r="8"
            fill={zoneColor}
            stroke="var(--surface-solid, #ffffff)"
            strokeWidth="2.5"
          />
          <circle cx="95" cy="95" r="2.5" fill="var(--surface-solid, #ffffff)" />
        </motion.g>

        {/* Scale labels */}
        <text x="16" y="109" fontSize="9" fill="var(--text-secondary)" textAnchor="middle">
          0
        </text>
        <text x="95" y="14" fontSize="9" fill="var(--text-secondary)" textAnchor="middle">
          {Math.round(max / 2)}
        </text>
        <text x="174" y="109" fontSize="9" fill="var(--text-secondary)" textAnchor="middle">
          {max}
        </text>
      </svg>

      <div style={{ fontSize: "1.5rem", fontWeight: 800, color: zoneColor, marginTop: -6 }}>
        {Math.round(displayValue * 10) / 10}
        <span style={{ fontSize: "0.85rem", fontWeight: 500, marginLeft: 2 }}>{unit}</span>
      </div>
      {subtitle && (
        <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>{subtitle}</div>
      )}
    </motion.div>
  );
}
