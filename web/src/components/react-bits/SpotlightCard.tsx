"use client";

import type { CSSProperties, PointerEvent, ReactNode } from "react";
import { useRef } from "react";
import "./SpotlightCard.css";

type SpotlightCardProps = {
  children: ReactNode;
  className?: string;
  spotlightColor?: string;
  borderColor?: string;
};

/**
 * TypeScript port of React Bits SpotlightCard (see ./LICENSE.md).
 * Adds a restrained pointer-tracking hairline border highlight with zero React re-renders.
 */
export function SpotlightCard({
  children,
  className = "",
  spotlightColor = "rgba(40, 78, 156, 0.14)",
  borderColor = "rgba(17, 24, 36, 0.12)",
}: SpotlightCardProps) {
  const ref = useRef<HTMLDivElement>(null);

  function handleMove(event: PointerEvent<HTMLDivElement>) {
    const node = ref.current;
    if (!node) return;
    const rect = node.getBoundingClientRect();
    node.style.setProperty("--spot-x", `${event.clientX - rect.left}px`);
    node.style.setProperty("--spot-y", `${event.clientY - rect.top}px`);
    node.style.setProperty("--spot-active", "1");
  }

  function handleLeave() {
    ref.current?.style.setProperty("--spot-active", "0");
  }

  const vars = {
    "--spotlight-card-surface": "var(--as-surface)",
    "--spotlight-card-border": borderColor,
    "--spotlight-card-shadow": "var(--as-shadow-surface)",
    "--spot-color": spotlightColor,
  } as CSSProperties;

  return (
    <div
      ref={ref}
      className={`spotlight-card ${className}`.trim()}
      style={vars}
      onPointerMove={handleMove}
      onPointerLeave={handleLeave}
    >
      <span
        className="spotlight-card__light"
        aria-hidden="true"
        style={{
          opacity: "var(--spot-active, 0)",
          transition: "opacity 220ms ease",
          background:
            "radial-gradient(280px circle at var(--spot-x, 50%) var(--spot-y, 50%), var(--spot-color), transparent 72%)",
        }}
      />
      <span className="spotlight-card__border" aria-hidden="true" />
      {children}
    </div>
  );
}
