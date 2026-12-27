"use client";

import { ArrowUpRight, CalendarDays, MapPin, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useEffect, useState, useSyncExternalStore } from "react";
import styles from "./schedule.module.css";

type PublicSession = {
  id: string;
  name: string;
  room: string;
  start: number;
  duration: number;
};

type PublicSchedule = {
  name: string;
  date: string;
  revision: number;
  sessions: PublicSession[];
  city?: string;
  zone?: string;
  rooms?: { id: string; name: string }[];
};

type ScheduleState = {
  token: string;
  schedule: PublicSchedule | null;
  previous: PublicSchedule | null;
  error?: string;
};

const format = (minutes: number) =>
  `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;

const subscribeToLocation = (listener: () => void) => {
  window.addEventListener("popstate", listener);
  return () => window.removeEventListener("popstate", listener);
};

export default function AttendeePage() {
  const [state, setState] = useState<ScheduleState | null>(null);
  const [attempt, setAttempt] = useState(0);
  const search = useSyncExternalStore(
    subscribeToLocation,
    () => window.location.search,
    () => "",
  );
  const token = new URLSearchParams(search).get("token") ?? "";

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    let pending = false;
    const refresh = async () => {
      if (pending) return;
      pending = true;
      try {
        const response = await fetch(
          `/api/v1/public/${encodeURIComponent(token)}/schedule`,
          { cache: "no-store", signal: controller.signal },
        );
        if (response.status === 404 || response.status === 410) {
          if (!controller.signal.aborted) {
            setState({
              token,
              schedule: null,
              previous: null,
              error: "This schedule link has expired or is unavailable. Ask the organizer for a current link.",
            });
          }
          return;
        }
        if (!response.ok) throw new Error("Schedule temporarily unavailable");
        const schedule: PublicSchedule = await response.json();
        if (!controller.signal.aborted) {
          setState((current) => {
            const sameEvent = current?.token === token ? current : null;
            const prior = sameEvent?.schedule;
            return {
              token,
              schedule,
              previous:
                prior && prior.revision !== schedule.revision
                  ? prior
                  : (sameEvent?.previous ?? null),
            };
          });
        }
      } catch {
        if (!controller.signal.aborted) {
          setState((current) => ({
            token,
            schedule: current?.token === token ? current.schedule : null,
            previous: current?.token === token ? current.previous : null,
            error: "Couldn’t refresh the schedule. Please try again.",
          }));
        }
      } finally {
        pending = false;
      }
    };
    void refresh();
    const timer = window.setInterval(refresh, 5000);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [attempt, token]);

  const current = state?.token === token ? state : null;
  const schedule = current?.schedule;
  const previous = new Map(
    current?.previous?.sessions.map((session) => [session.id, session]),
  );
  const roomNames = new Map(
    schedule?.rooms?.map((room) => [room.id, room.name]),
  );
  const previousRoomNames = new Map(
    current?.previous?.rooms?.map((room) => [room.id, room.name]),
  );
  const zone =
    schedule?.zone === "Asia/Kolkata" ? "India Standard Time" : schedule?.zone;
  const retry = () => setAttempt((count) => count + 1);

  return (
    <main className={styles.shell}>
      <header className={styles.header}>
        <Link className={styles.wordmark} href="/">
          <svg className={styles.mark} viewBox="0 0 40 28" fill="none" stroke="currentColor" strokeWidth="4" aria-hidden="true">
            <path d="M1 24H7L18 4L23 13M14 24L20 14L26 24H39M25 4L36 24" />
          </svg>
          Aftershock
        </Link>
        <span>Attendee schedule</span>
      </header>

      <div className={styles.content}>
        <section className={styles.title}>
          <h1>{schedule?.name ?? "Event schedule"}</h1>
          {schedule && (
            <div className={styles.details}>
              <time dateTime={schedule.date}>{schedule.date}</time>
              {schedule.city && (
                <span>
                  <MapPin size={15} aria-hidden="true" />
                  {schedule.city}
                </span>
              )}
            </div>
          )}
        </section>

        {schedule ? (
          <section className={styles.program} aria-labelledby="program-title">
            <div className={styles.programHeader}>
              <div>
                <h2 id="program-title">Program</h2>
                <p role="status" className={styles.version}>
                  <span aria-hidden="true" />
                  Published schedule · Revision {schedule.revision}
                </p>
              </div>
              <a
                className={styles.calendar}
                href={`/api/v1/public/${encodeURIComponent(token)}/calendar.ics`}
              >
                <CalendarDays size={18} aria-hidden="true" /> Add to calendar
              </a>
            </div>
            {current.error && (
              <div className={styles.notice} role="status">
                Showing the last available schedule.
                <button type="button" onClick={retry}>
                  <RefreshCw size={15} aria-hidden="true" /> Refresh
                </button>
              </div>
            )}
            {zone && <p className={styles.zone}>All times in {zone}</p>}
            <ol className={styles.list}>
              {[...schedule.sessions].sort((a, b) => a.start - b.start).map((session) => {
                const prior = previous.get(session.id);
                const moved = prior && prior.room !== session.room;
                const rescheduled = prior && prior.start !== session.start;
                const changeLabel = moved && rescheduled ? "Room and time changed" : moved ? "Room changed" : "Time changed";
                return (
                  <li key={session.id}>
                    <div className={styles.time}>
                      <time dateTime={format(session.start)}>{format(session.start)}</time>
                      <span>until {format(session.start + session.duration)}</span>
                    </div>
                    <div>
                      <h3>{session.name}</h3>
                      <p><MapPin size={15} aria-hidden="true" />{roomNames.get(session.room) ?? session.room}</p>
                    </div>
                    {prior && (moved || rescheduled) && (
                      <div className={styles.change}>
                        <span className={styles.changed}>{changeLabel}</span>
                        <p>Previously {previousRoomNames.get(prior.room) ?? prior.room} at {format(prior.start)}</p>
                      </div>
                    )}
                  </li>
                );
              })}
            </ol>
          </section>
        ) : (
          <div className={styles.notice} role="status">
            {current?.error ||
              (token
                ? "Loading schedule…"
                : "Open the schedule link shared by your organizer.")}
            {token && current?.error && (
              <button type="button" onClick={retry}>
                <RefreshCw size={15} aria-hidden="true" /> Try again
              </button>
            )}
          </div>
        )}
      </div>

      <footer className={styles.footer}>
        <Link href="/workbench/">Organizer workbench <ArrowUpRight size={15} aria-hidden="true" /></Link>
      </footer>
    </main>
  );
}
