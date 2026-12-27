import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, CircleCheck } from "lucide-react";
import RecoveryLoop from "../components/landing/recovery-loop";
import styles from "../components/landing/landing.module.css";

export const metadata: Metadata = {
  title: "Aftershock | Recovery that survives disruption",
  description:
    "An agentic event-recovery workbench that verifies schedule repairs, preserves completed actions when conditions change, and publishes a consistent attendee schedule under organizer control.",
};

const demo = "/workbench/?demo=1";
const source = "https://github.com/PrathamKapoor/Aftershock";

const loopStages = [
  "Detect",
  "Plan",
  "Verify",
  "Approve",
  "Execute",
  "Recover",
  "Publish",
];

const comparisons = [
  {
    aspect: "Stale approvals",
    ordinary: "Old decision silently overwrites new conditions.",
    aftershock: "Revision and digest checks reject obsolete approvals.",
  },
  {
    aspect: "Completed actions",
    ordinary: "Restarting from scratch drops or redoes finished work.",
    aftershock: "Committed volunteer redirects and receipts stay recorded.",
  },
  {
    aspect: "Retries & duplicates",
    ordinary: "Re-running execution risks duplicate assignments.",
    aftershock: "Transactional idempotency keys guard modeled effects.",
  },
  {
    aspect: "Public schedule",
    ordinary: "Organizers and attendees drift out of sync.",
    aftershock: "Published schedule and .ics calendar verified by readback.",
  },
];

const schedule = [
  {
    session: "Opening keynote",
    original: "Auditorium A · 10:00",
    published: "Studio B · 10:00",
  },
  {
    session: "Design workshop",
    original: "Studio B · 10:00",
    published: "Seminar C · 10:00",
  },
  {
    session: "Lunch",
    original: "Courtyard · 13:00",
    published: "Courtyard · 13:00",
  },
];

const evidence = [
  { metric: "30/30", label: "Original feasibility checks matched exhaustive enumeration." },
  { metric: "108/108", label: "Completed expanded benchmark comparisons matched oracle." },
  { metric: "12", label: "Budget-limited searches returned unknown instead of guessing." },
  { metric: "0/104", label: "Displayed plans contained a hard-constraint violation." },
  { metric: "1", label: "Volunteer redirect retained across process interruption." },
];

const architecture = [
  {
    title: "Optional read-only investigation",
    detail: "Bounded NVIDIA Inkling note parsing uses read-only tools only; never approves or commits.",
  },
  {
    title: "Deterministic planning",
    detail: "Bounded search evaluates capacity, AV, hours, speaker conflicts, pinned sessions, and cost.",
  },
  {
    title: "Independent validation",
    detail: "A separate validator checks every hard constraint before options reach the organizer.",
  },
  {
    title: "Human approval boundary",
    detail: "Approvals bind the chosen plan, revision, digest, and explicit side effects.",
  },
  {
    title: "Durable execution & recovery",
    detail: "PostgreSQL persistence and receipt keys preserve completed effects when replanning.",
  },
  {
    title: "Public readback verification",
    detail: "Read-only attendee schedule and .ics calendar are checked against the approved revision.",
  },
];

function Mark() {
  return (
    <span className={styles.brandMark}>
      <svg
        viewBox="0 0 40 28"
        width="14"
        height="10"
        fill="none"
        stroke="currentColor"
        strokeWidth="4.2"
        aria-hidden="true"
      >
        <path d="M1 24H7L18 4L23 13M14 24L20 14L26 24H39M25 4L36 24" />
      </svg>
    </span>
  );
}

export default function Home() {
  return (
    <div className={styles.landing}>
      <div className={styles.heroBackdrop} aria-hidden="true" />
      <a className={styles.skip} href="#overview">
        Skip to content
      </a>

      <div className={styles.headerWrap}>
        <header className={styles.header}>
          <Link className={styles.brand} href="/" prefetch={false}>
            <Mark />
            <span>Aftershock</span>
          </Link>
          <nav className={styles.nav} aria-label="Primary">
            <a href="#workflow">Workflow</a>
            <a href="#recovery">Recovery</a>
            <a href="#evidence">Evidence</a>
            <a href="#architecture">Architecture</a>
            <a href={source} target="_blank" rel="noreferrer">
              GitHub
            </a>
          </nav>
          <Link className={styles.navAction} href="/workbench/" prefetch={false}>
            Open workbench <ArrowUpRight size={13} aria-hidden="true" />
          </Link>
        </header>
      </div>

      <main id="overview">
        <section className={styles.hero}>
          <p className={styles.wordmark}>AFTERSHOCK</p>
          <h1 className={styles.headline}>Recovery that survives disruption.</h1>
          <p className={styles.lead}>
            An agentic event-recovery workbench that verifies schedule repairs,
            preserves completed actions when conditions change, and publishes a
            consistent attendee schedule under organizer control.
          </p>
          <div className={styles.actions}>
            <Link
              className={`${styles.cta} ${styles.ctaPrimary}`}
              href={demo}
              prefetch={false}
            >
              Run the recovery demo <ArrowRight size={15} aria-hidden="true" />
            </Link>
            <Link
              className={`${styles.cta} ${styles.ctaSecondary}`}
              href="/workbench/"
              prefetch={false}
            >
              Explore the workbench <ArrowUpRight size={14} aria-hidden="true" />
            </Link>
          </div>
          <p className={styles.heroMeta}>
            No account required · Fictional Harbour Summit event · Structured recovery mode
          </p>
        </section>

        <section className={styles.stageWrap} aria-label="Recovery illustration">
          <RecoveryLoop />
        </section>

        <section className={styles.section} id="workflow">
          <h2 className={styles.sectionTitle}>
            Recover the workflow, not just the timetable.
          </h2>
          <p className={styles.sectionLead}>
            Interrupting an already-approved repair is harder than initial
            rescheduling. Aftershock tracks every stage from detection through
            public verification.
          </p>
          <div className={styles.loopStrip} aria-label="Recovery workflow stages">
            {loopStages.map((stage, idx) => (
              <span key={stage} style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                <span
                  className={`${styles.loopStage} ${stage === "Recover" ? styles.loopStageActive : ""}`}
                >
                  {stage}
                </span>
                {idx < loopStages.length - 1 && (
                  <span className={styles.loopArrow} aria-hidden="true">
                    →
                  </span>
                )}
              </span>
            ))}
          </div>

          <table className={styles.compareTable}>
            <thead>
              <tr>
                <th>Guarantee</th>
                <th>Ordinary rescheduling</th>
                <th>Interruption-safe recovery</th>
              </tr>
            </thead>
            <tbody>
              {comparisons.map((row) => (
                <tr key={row.aspect}>
                  <td>{row.aspect}</td>
                  <td>{row.ordinary}</td>
                  <td>{row.aftershock}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section className={styles.section} id="recovery">
          <div className={styles.split}>
            <div>
              <h2 className={styles.sectionTitle}>
                A second disruption never resets completed work.
              </h2>
              <p className={styles.sectionLead}>
                Mid-recovery, Hall D and Studio B both close. Aftershock rejects
                the stale approval, keeps the committed volunteer redirect once,
                and requires a fresh organizer approval before updating
                attendees.
              </p>
            </div>
            <div className={styles.diffPanel}>
              <div className={styles.diffTitle}>
                <strong>Published recovery diff</strong>
                <span className={styles.diffMeta}>Revision 5</span>
              </div>
              <table className={styles.diffTable}>
                <thead>
                  <tr>
                    <th>Session</th>
                    <th>Original</th>
                    <th>Published</th>
                  </tr>
                </thead>
                <tbody>
                  {schedule.map((row) => (
                    <tr key={row.session}>
                      <td>{row.session}</td>
                      <td className={styles.diffOrig}>{row.original}</td>
                      <td className={styles.diffPub}>{row.published}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className={styles.receiptLine}>
                <CircleCheck size={15} aria-hidden="true" />
                <span>
                  Volunteer redirect retained once from the interrupted approval
                  — zero duplicate roster inserts on retry.
                </span>
              </div>
            </div>
          </div>
        </section>

        <section className={styles.section} id="evidence">
          <h2 className={styles.sectionTitle}>
            Verified synthetic evidence, clear boundaries.
          </h2>
          <p className={styles.sectionLead}>
            Measured on synthetic event benchmarks and a process-interruption
            test. The public demo runs in structured manual mode; optional live
            NVIDIA Inkling inference is not claimed verified on this deployment.
          </p>
          <div className={styles.evidenceGrid}>
            {evidence.map((item) => (
              <div key={item.label}>
                <span className={styles.metricValue}>{item.metric}</span>
                <span className={styles.metricLabel}>{item.label}</span>
              </div>
            ))}
          </div>
        </section>

        <section className={styles.section} id="architecture">
          <h2 className={styles.sectionTitle}>
            Deterministic planning beneath explicit human control.
          </h2>
          <ul className={styles.archList}>
            {architecture.map((item) => (
              <li key={item.title}>
                <strong>{item.title}</strong>
                <span>{item.detail}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className={styles.closing}>
          <h2 className={styles.sectionTitle}>
            Plans change. Completed work stays completed.
          </h2>
          <div className={styles.actions}>
            <Link
              className={`${styles.cta} ${styles.ctaPrimary}`}
              href={demo}
              prefetch={false}
            >
              Run the recovery demo <ArrowRight size={15} aria-hidden="true" />
            </Link>
            <a
              className={`${styles.cta} ${styles.ctaSecondary}`}
              href={source}
              target="_blank"
              rel="noreferrer"
            >
              View source on GitHub <ArrowUpRight size={14} aria-hidden="true" />
            </a>
          </div>
        </section>
      </main>

      <footer className={styles.footer}>
        <span>Aftershock · Built by Pratham Kapoor</span>
        <span>
          <Link href="/workbench/" prefetch={false}>
            Workbench
          </Link>{" "}
          ·{" "}
          <a href={source} target="_blank" rel="noreferrer">
            GitHub
          </a>
        </span>
      </footer>
    </div>
  );
}
