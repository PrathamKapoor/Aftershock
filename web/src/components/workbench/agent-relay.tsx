"use client";

import styles from "./agent-relay.module.css";

const STAGES = [
  { id: "incident", label: "Incident" },
  { id: "analyze", label: "Analysis" },
  { id: "compare", label: "Compare" },
  { id: "approve", label: "Approval" },
  { id: "execute", label: "Recover" },
  { id: "verify", label: "Verify" },
] as const;

export type RelayState = {
  hasClosures: boolean;
  busy: boolean;
  ready: boolean;
  paused: boolean;
  redirected: boolean;
  verified: boolean;
  blocked: boolean;
};

/**
 * Driven strictly by real API run state — never fabricates agent steps or timers.
 */
export function AgentRelay({
  hasClosures,
  busy,
  ready,
  paused,
  redirected,
  verified,
  blocked,
}: RelayState) {
  let activeIndex = 0;
  if (verified) activeIndex = 5;
  else if (paused) activeIndex = 4;
  else if (ready && redirected) activeIndex = 3;
  else if (ready) activeIndex = 2;
  else if (busy && hasClosures) activeIndex = 1;
  else if (blocked) activeIndex = 1;
  else if (hasClosures) activeIndex = 0;

  return (
    <nav className={styles.relay} aria-label="Recovery stage">
      <ol className={styles.list}>
        {STAGES.map((stage, index) => {
          const status = verified
            ? "done"
            : index < activeIndex
              ? "done"
              : index === activeIndex
                ? blocked
                  ? "blocked"
                  : paused
                    ? "paused"
                    : "active"
                : "pending";
          return (
            <li
              key={stage.id}
              className={styles.step}
              data-status={status}
              aria-current={status === "active" || status === "paused" ? "step" : undefined}
            >
              <span className={styles.dot} aria-hidden="true" />
              <span className={styles.text}>{stage.label}</span>
              {index < STAGES.length - 1 && (
                <span className={styles.line} aria-hidden="true" />
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
