import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, CircleCheck } from "lucide-react";
import RecoveryLoop from "../components/landing/recovery-loop";
import styles from "../components/landing/landing.module.css";

export const metadata: Metadata = {
  title: "Aftershock | Event recovery",
  description:
    "Recover a live event schedule after a room closure, compare safe repairs, and publish an approved update.",
};

const demo = "/workbench/?demo=1";
const source = "https://github.com/PrathamKapoor/Aftershock";

const workflow = [
  {
    title: "Incident",
    detail: "Mark a room unavailable and set the affected time window.",
  },
  {
    title: "Analysis",
    detail: "Check capacity, AV, speaker limits, and pinned commitments.",
  },
  {
    title: "Decision",
    detail: "Compare feasible plans with explicit trade-offs before approving.",
  },
  {
    title: "Verification",
    detail: "Publish once, keep receipts across interruptions, and update guests.",
  },
];

const evidence = [
  { metric: "30/30", label: "Original feasibility checks matched exhaustive enumeration." },
  { metric: "108/108", label: "Completed comparisons matched in the expanded benchmark." },
  { metric: "12", label: "Budget-limited searches returned unknown instead of guessing." },
  { metric: "0/104", label: "Displayed plans contained a hard-constraint violation." },
  { metric: "1", label: "Volunteer redirect preserved across a process interruption." },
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
            <a href="#workflow">How it works</a>
            <a href="#recovery">Recovery</a>
            <a href="#evidence">Evidence</a>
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
          <div className={styles.heroCopy}>
            <h1 className={styles.headline}>
              Recover an event when the schedule breaks.
            </h1>
            <p className={styles.lead}>
              When a room becomes unavailable or a session is disrupted,
              Aftershock evaluates feasible schedule repairs, explains the
              trade-offs, and lets organizers approve a verified recovery.
            </p>
            <div className={styles.actions}>
              <Link
                className={`${styles.cta} ${styles.ctaPrimary}`}
                href="/workbench/"
                prefetch={false}
              >
                Open workbench
              </Link>
              <Link className={styles.textLink} href={demo} prefetch={false}>
                Run the recovery demo <ArrowRight size={14} aria-hidden="true" />
              </Link>
            </div>
            <p className={styles.heroMeta}>
              Simulated Harbour Summit · No account required · PostgreSQL-backed
            </p>
          </div>

          <div className={styles.heroVisual} aria-label="Recovery illustration">
            <RecoveryLoop />
          </div>
        </section>

        <section className={styles.section} id="workflow">
          <h2 className={styles.sectionTitle}>
            Built around recovery decisions, not manual rescheduling.
          </h2>
          <div className={styles.flowStrip}>
            {workflow.map((item) => (
              <div className={styles.flowItem} key={item.title}>
                <strong>{item.title}</strong>
                <p>{item.detail}</p>
              </div>
            ))}
          </div>
        </section>

        <section className={styles.section} id="recovery">
          <div className={styles.split}>
            <div>
              <h2 className={styles.sectionTitle}>
                Even the backup plan can fail mid-execution.
              </h2>
              <p className={styles.sectionLead}>
                When Hall D and Studio B both go offline after a volunteer
                redirect is already committed, Aftershock rejects the stale
                approval, preserves the redirect once, and proposes a new valid
                schedule with zero duplicate assignments.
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
          <div className={styles.split}>
            <div>
              <h2 className={styles.sectionTitle}>
                Measured against exhaustive enumeration.
              </h2>
              <p className={styles.sectionLead}>
                Deterministic solver checks run on every path. This public demo
                uses structured manual input; live NVIDIA Inkling inference
                requires a server-side credential.
              </p>
            </div>
            <ul className={styles.evidenceList}>
              {evidence.map((item) => (
                <li key={item.label}>
                  <span className={styles.metricValue}>{item.metric}</span>
                  <span className={styles.metricLabel}>{item.label}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>
      </main>

      <footer className={styles.footer}>
        <span>Aftershock · Harbour Summit synthetic demo</span>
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
