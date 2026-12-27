"use client";

export type MarkTone = "idle" | "active" | "warning" | "ok" | "danger";

export function StatusMark({
  tone,
  label,
}: {
  tone: MarkTone;
  label: string;
}) {
  const color =
    tone === "ok"
      ? "#0f766e"
      : tone === "warning"
        ? "#b45309"
        : tone === "danger"
          ? "#b4232c"
          : tone === "active"
            ? "#2d55a0"
            : "#94a3b8";
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 6,
        fontSize: 12,
        fontWeight: 500,
        color: tone === "idle" ? "var(--as-subtle)" : color,
        whiteSpace: "nowrap",
      }}
    >
      <span
        aria-hidden="true"
        style={{
          width: 6,
          height: 6,
          borderRadius: "50%",
          background: color,
          boxShadow:
            tone === "active" ? "0 0 0 3px rgba(45, 85, 160, 0.16)" : undefined,
        }}
      />
      {label}
    </span>
  );
}
