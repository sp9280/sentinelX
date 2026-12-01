import { motion } from "motion/react";

export function StatCard({ title, value, subtitle, icon: Icon, accentColor }) {
  return (
    <motion.div
      className="card"
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      style={{ display: "flex", flexDirection: "column", gap: 6 }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span style={{ fontSize: "0.8rem", color: "var(--text-secondary)", fontWeight: 500 }}>
          {title}
        </span>
        {Icon && <Icon size={16} style={{ color: accentColor || "var(--accent)" }} />}
      </div>
      <div style={{ fontSize: "1.65rem", fontWeight: 700, letterSpacing: "-0.02em" }}>{value}</div>
      {subtitle && (
        <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>{subtitle}</div>
      )}
    </motion.div>
  );
}
