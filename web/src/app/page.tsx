import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, CircleCheck } from "lucide-react";
import RecoveryLoop from "../components/landing/recovery-loop";
import { SpotlightCard } from "../components/react-bits/SpotlightCard";
import styles from "../components/landing/landing.module.css";

export const metadata: Metadata = {
  title: "Aftershock | Event recovery",
  description:
    "Recover a live event schedule after a room closure, compare safe repairs, and publish an approved update.",
};

const demo = "/workbench/?demo=1";
const source = "https://github.com/PrathamKapoor/Aftershock";

const steps = [
  {
    num: "01",
    title: "Report the closure",
    description:
      "Record which room went offline and when. The constraint solver checks room hours, capacity, AV equipment, speaker departures, and pinned sessions.",
  },
  {
    num: "02",
    title: "Compare safe repairs",
    description:
      "Review feasible room and time moves ranked by fewest moves, least delay, or lowest cost. Nothing changes for attendees until an organizer approves.",
  },
  {
    num: "03",
    title: "Recover mid-flight",
    description:
      "If a second room closes after a volunteer redirect is already committed, Aftershock invalidates the stale approval, preserves the receipt, and replans once.",
  },
];

const evidence = [
  {
    metric: "30/30",
    label: "Original feasibility checks matched exhaustive enumeration",
  },
  {
    metric: "108/108",
    label: "Completed comparisons matched in the expanded benchmark",
  },
  {
    metric: "12",
    label: "Budget-limited searches returned unknown instead of guessing",
  },
  {
    metric: "0/104",
    label: "Displayed plans with a hard-constraint violation",
  },
  {
    metric: "1",
    label: "Volunteer redirect kept intact across a process interruption",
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

function Mark() {
  return (
    <span className={styles.brandMark}>
      <svg
        viewBox="0 0 40 28"
        width="16"
        height="12"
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
            <a href="#how-it-works">How it works</a>
            <a href="#second-failure">Second failure</a>
            <a href="#evidence">Evidence</a>
            <a href={source} target="_blank" rel="noreferrer">
              GitHub
            </a>
          </nav>
          <Link className={styles.navAction} href="/workbench/" prefetch={false}>
            Open workbench <ArrowUpRight size={14} aria-hidden="true" />
          </Link>
        </header>
      </div>

      <main id="overview">
        <section className={styles.hero}>
          <h1 className={styles.headline}>
            What happens when the backup plan{" "}
            <span className={styles.headlineAccent}>breaks?</span>
          </h1>
          <p className={styles.lead}>
            Aftershock checks room rules, compares safe schedule repairs, and
            keeps completed work in place even when a second room closes
            halfway through recovery.
          </p>
          <div className={styles.actions}>
            <Link
              className={`${styles.cta} ${styles.ctaPrimary}`}
              href={demo}
              prefetch={false}
            >
              Run the recovery demo <ArrowRight size={16} aria-hidden="true" />
            </Link>
            <Link
              className={`${styles.cta} ${styles.ctaSecondary}`}
              href="/workbench/"
              prefetch={false}
            >
              Open workbench <ArrowUpRight size={15} aria-hidden="true" />
            </Link>
          </div>
          <p className={styles.heroMeta}>
            Simulated Harbour Summit · No account required · PostgreSQL-backed
          </p>
        </section>

        <section className={styles.stageWrap} aria-label="Recovery illustration">
          <RecoveryLoop />
        </section>

        <section className={styles.section} id="how-it-works">
          <p className={styles.index}>01 / How it works</p>
          <h2 className={styles.sectionTitle}>
            From disruption to a verified update in three steps.
          </h2>
          <p className={styles.sectionLead}>
            Every proposed change stays traceable to the constraint solver and
            requires explicit organizer approval before attendees see it.
          </p>
          <ol className={styles.ledger}>
            {steps.map((step) => (
              <li key={step.num}>
                <span className={styles.ledgerNum}>{step.num}</span>
                <h3>{step.title}</h3>
                <p>{step.description}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className={styles.section} id="second-failure">
          <div className={styles.split}>
            <div>
              <p className={styles.index}>02 / Second failure</p>
              <h2 className={styles.sectionTitle}>
                Even the recovery plan can fail.
              </h2>
              <p className={styles.sectionLead}>
                Mid-execution, Hall D and Studio B both go offline. The earlier
                approval is automatically rejected as stale, the volunteer
                redirect already committed at Auditorium A stays intact once,
                and a fresh feasible schedule is published with no duplicate
                assignment.
              </p>
            </div>
            <SpotlightCard className={styles.spotlightPanel}>
              <div className={styles.diffTitle}>
                <strong>Published recovery diff</strong>
                <span className={styles.diffBadge}>Revision 5</span>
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
                <CircleCheck size={16} aria-hidden="true" />
                <span>
                  Volunteer redirect retained once from the interrupted approval
                  — zero duplicate roster inserts on retry.
                </span>
              </div>
            </SpotlightCard>
          </div>
        </section>

        <section className={styles.section} id="evidence">
          <p className={styles.index}>03 / Measured evidence</p>
          <h2 className={styles.sectionTitle}>
            Tested against exhaustive enumeration and real interruption.
          </h2>
          <p className={styles.sectionLead}>
            Synthetic benchmark results reproduced across seeded event layouts
            and a genuine process-restart recovery test.
          </p>
          <div className={styles.metrics}>
            {evidence.map((item) => (
              <div className={styles.metric} key={item.label}>
                <span className={styles.metricValue}>{item.metric}</span>
                <span className={styles.metricLabel}>{item.label}</span>
              </div>
            ))}
          </div>
        </section>

        <section className={styles.closing}>
          <div>
            <p className={styles.index}>Ready to inspect</p>
            <h2 className={styles.sectionTitle}>
              See how Aftershock handles a second closure.
            </h2>
          </div>
          <div className={styles.actions}>
            <Link
              className={`${styles.cta} ${styles.ctaPrimary}`}
              href={demo}
              prefetch={false}
            >
              Run the recovery demo <ArrowRight size={16} aria-hidden="true" />
            </Link>
            <a
              className={`${styles.cta} ${styles.ctaSecondary}`}
              href={source}
              target="_blank"
              rel="noreferrer"
            >
              View source <ArrowUpRight size={15} aria-hidden="true" />
            </a>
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
