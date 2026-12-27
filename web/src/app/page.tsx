import type { Metadata } from "next";
import Link from "next/link";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  CircleCheck,
  CornerDownRight,
  MapPin,
  TriangleAlert,
} from "lucide-react";
import RecoveryLoop from "../components/landing/recovery-loop";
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
    title: "Report the closure",
    description:
      "Record which room is unavailable and when. The solver checks venue hours, capacity, equipment, and session dependencies.",
  },
  {
    title: "Review a repair",
    description:
      "Compare feasible room and time changes. An organizer decides what to approve before the attendee schedule changes.",
  },
  {
    title: "Publish and verify",
    description:
      "Carry out the approved actions once, then check that the public schedule and downloadable calendar agree.",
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
  { metric: "12", label: "Budget-limited searches returned unknown" },
  {
    metric: "0/104",
    label: "Displayed plans with a hard-constraint violation",
  },
  { metric: "1", label: "Volunteer redirect recorded across an interruption" },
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
      <svg viewBox="0 0 40 28" width="20" height="15" fill="none" stroke="currentColor" strokeWidth="4" aria-hidden="true">
        <path d="M1 24H7L18 4L23 13M14 24L20 14L26 24H39M25 4L36 24" />
      </svg>
    </span>
  );
}

function DemoLink({ className }: { className: string }) {
  return (
    <Link className={`${styles.cta} ${className}`} href={demo} prefetch={false}>
      Run the recovery demo <ArrowRight size={17} aria-hidden="true" />
    </Link>
  );
}

export default function Home() {
  return (
    <div className={styles.landing}>
      <a className={styles.skip} href="#overview">
        Skip to content
      </a>
      <div className={styles.dark}>
        <header className={`${styles.header} ${styles.wrap}`}>
          <Link className={styles.brand} href="/" aria-label="Aftershock home">
            <Mark />
            Aftershock
          </Link>
          <nav className={styles.nav} aria-label="Main navigation">
            <a href="#overview">Overview</a>
            <a href="#how-it-works">How it works</a>
            <a href="#recovery-demo">Recovery demo</a>
            <a href="#engineering">Engineering</a>
          </nav>
          <Link
            className={styles.headerLink}
            href="/workbench/"
            prefetch={false}
          >
            Workbench <ArrowUpRight size={15} aria-hidden="true" />
          </Link>
        </header>
      </div>
      <main id="overview">
        <div className={styles.dark}>
          <div className={styles.wrap}>
            <section className={styles.hero} aria-labelledby="hero-title">
              <div className={styles.heroCopy}>
                <p className={styles.kicker}>
                  <i aria-hidden="true" /> Event recovery workbench
                </p>
                <h1 id="hero-title">
                  What happens when the backup plan breaks?
                </h1>
                <p className={styles.heroDescription}>
                  Repair a disrupted event schedule, keep completed work in
                  place, and publish the update only after an organizer approves
                  it.
                </p>
                <div className={styles.heroActions}>
                  <DemoLink className={styles.primary} />
                  <Link
                    className={`${styles.cta} ${styles.secondary}`}
                    href="/workbench/"
                    prefetch={false}
                  >
                    Open workbench
                  </Link>
                </div>
              </div>
              <RecoveryLoop />
            </section>
            <a className={styles.readMore} href="#how-it-works">
              <ArrowDown size={15} aria-hidden="true" /> How recovery works
            </a>
          </div>
        </div>

        <div className={styles.paper}>
          <section
            id="how-it-works"
            className={`${styles.section} ${styles.wrap}`}
            aria-labelledby="process-title"
          >
            <div className={styles.sectionIntro}>
              <h2 id="process-title">
                One room closes.
                <br />
                The whole schedule feels it.
              </h2>
              <p>
                A room change can affect a speaker, a shared projector, and
                everyone already heading to the old door. Aftershock gives the
                organizer a way to compare the consequences before committing to
                a repair.
              </p>
            </div>
            <ol className={styles.process}>
              {steps.map((step, index) => (
                <li key={step.title}>
                  <span className={styles.stepNumber}>
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <div>
                    <h3>{step.title}</h3>
                    <p>{step.description}</p>
                  </div>
                </li>
              ))}
            </ol>
          </section>

          <section
            id="recovery-demo"
            className={`${styles.story} ${styles.wrap}`}
            aria-labelledby="demo-title"
          >
            <div className={styles.storyCopy}>
              <p className={styles.storyLabel}>
                <MapPin size={16} aria-hidden="true" /> Harbour Summit, Mumbai
              </p>
              <h2 id="demo-title">The second closure is the real test.</h2>
              <p>
                The keynote was headed to Hall D when a second incident blocked
                Hall D and Studio B at 11:00. The old approval became stale. The
                volunteer was already at Auditorium A and stayed there.
              </p>
              <p>
                With the redirect preserved, the organizer approved a 10:00
                keynote in Studio B and moved the workshop to Seminar C. Lunch
                stayed put.
              </p>
              <DemoLink className={styles.paperButton} />
            </div>
            <div className={styles.preview}>
              <div className={styles.previewTop}>
                <strong>Harbour Summit</strong>
                <span>Demo schedule</span>
              </div>
              <div className={styles.previewEvent}>
                <TriangleAlert size={17} aria-hidden="true" />
                <span>Hall D and Studio B close at 11:00</span>
              </div>
              <table
                className={styles.previewTable}
                aria-label="Original and published Harbour Summit schedule"
              >
                <thead>
                  <tr>
                    <th scope="col">Session</th>
                    <th scope="col">Original</th>
                    <th scope="col">Published</th>
                  </tr>
                </thead>
                <tbody>
                  {schedule.map(({ session, original, published }) => (
                    <tr key={session}>
                      <th scope="row">{session}</th>
                      <td>{original}</td>
                      <td>{published}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className={styles.previewReceipt}>
                <CircleCheck size={16} aria-hidden="true" /> Volunteer redirect
                retained once
              </div>
            </div>
          </section>

          <section
            id="engineering"
            className={`${styles.section} ${styles.wrap} ${styles.engineering}`}
            aria-labelledby="engineering-title"
          >
            <div className={styles.sectionIntro}>
              <h2 id="engineering-title">What the evidence shows.</h2>
              <p>
                These checks use synthetic events. Completed searches were
                compared with exhaustive enumeration. An interrupted run tested
                whether the saved redirect could survive a restart.
              </p>
            </div>
            <dl className={styles.evidence}>
              {evidence.map(({ metric, label }) => (
                <div key={metric}>
                  <dt>{label}</dt>
                  <dd>{metric}</dd>
                </div>
              ))}
            </dl>
            <a
              className={styles.evidenceLink}
              href={`${source}/blob/main/docs/phase2.md`}
            >
              Read the evidence and methodology{" "}
              <ArrowUpRight size={15} aria-hidden="true" />
            </a>
          </section>
        </div>

        <div className={styles.dark}>
          <section
            className={`${styles.final} ${styles.wrap}`}
            aria-labelledby="final-title"
          >
            <div>
              <CornerDownRight size={24} aria-hidden="true" />
              <h2 id="final-title">Take the organizer seat.</h2>
              <p>
                Follow the Harbour Summit recovery from the first closure
                through the attendee calendar.
              </p>
            </div>
            <DemoLink className={styles.primary} />
          </section>
        </div>
      </main>
      <div className={styles.dark}>
        <footer className={`${styles.footer} ${styles.wrap}`}>
          <Link className={styles.brand} href="/" aria-label="Aftershock home">
            <Mark />
            Aftershock
          </Link>
          <div>
            <Link href="/workbench/" prefetch={false}>
              Workbench
            </Link>
            <a href={source}>
              Source code <ArrowUpRight size={14} aria-hidden="true" />
            </a>
          </div>
        </footer>
      </div>
    </div>
  );
}
