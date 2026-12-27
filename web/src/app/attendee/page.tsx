"use client";

import Link from "next/link";
import { useEffect, useState, useSyncExternalStore } from "react";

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
const format = (minutes: number) =>
  `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;

export default function AttendeePage() {
  const [schedule, setSchedule] = useState<PublicSchedule | null>(null);
  const [error, setError] = useState("");
  const search = useSyncExternalStore(
    (listener) => {
      window.addEventListener("popstate", listener);
      return () => window.removeEventListener("popstate", listener);
    },
    () => window.location.search,
    () => "",
  );
  const token = new URLSearchParams(search).get("token") ?? "";

  useEffect(() => {
    if (!token) return;
    let active = true;
    const refresh = async () => {
      try {
        const response = await fetch(
          `/api/v1/public/${encodeURIComponent(token)}/schedule`,
          { cache: "no-store" },
        );
        const value: unknown = await response.json();
        if (!response.ok)
          throw new Error("This public schedule could not be loaded.");
        if (active) {
          setSchedule(value as PublicSchedule);
          setError("");
        }
      } catch (reason) {
        if (active)
          setError(
            reason instanceof Error ? reason.message : "Schedule unavailable.",
          );
      }
    };
    void refresh();
    const timer = window.setInterval(() => {
      void refresh();
    }, 5000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [token]);

  return (
    <main className="attendee-shell">
      <header className="attendee-header">
        <Link className="brand" href="/">
          <span className="mark">A</span>
          <span>
            AFTERSHOCK<small>ATTENDEE SCHEDULE</small>
          </span>
        </Link>
        <span className="mode-tag">PUBLIC VIEW</span>
      </header>
      <section className="attendee-content">
        <p className="eyebrow">
          {schedule?.name ?? "EVENT SCHEDULE"} <span>·</span>{" "}
          {schedule?.city ?? "EVENT VENUE"}
        </p>
        <h1>{schedule?.name ?? "Your schedule"}</h1>
        <p className="attendee-date">
          {schedule?.date ?? "EVENT DATE"} <span>·</span>{" "}
          {schedule?.zone ?? "LOCAL TIME"}
        </p>
        {schedule ? (
          <>
            {error && <p role="alert">Offline · Last known schedule</p>}
            <div className="published-note">
              <span className="live-dot" /> PUBLISHED UPDATE{" "}
              <span>REV {String(schedule.revision).padStart(2, "0")}</span>
            </div>
            <ol className="agenda">
              {[...schedule.sessions]
                .sort((a, b) => a.start - b.start)
                .map((session) => (
                  <li key={session.id}>
                    <time>
                      {format(session.start)}
                      <small>
                        – {format(session.start + session.duration)}
                      </small>
                    </time>
                    <div>
                      <h2>{session.name}</h2>
                      <p>
                        {schedule.rooms?.find(
                          (room) => room.id === session.room,
                        )?.name ?? session.room}{" "}
                        <span>·</span>{" "}
                        {session.id === "L"
                          ? "LUNCH / ALL ATTENDEES"
                          : "SESSION"}
                      </p>
                    </div>
                    <span className="agenda-marker" />
                  </li>
                ))}
            </ol>
            <a
              className="calendar-link"
              href={`/api/v1/public/${encodeURIComponent(token)}/calendar.ics`}
            >
              ADD TO CALENDAR ↗
            </a>
          </>
        ) : (
          <div className="attendee-error" role="status">
            {error ||
              (token
                ? "Loading the latest published schedule…"
                : "This link is missing its public schedule token.")}
          </div>
        )}
      </section>
      <footer className="attendee-footer">
        AFTERSHOCK RESPONSE SYSTEM <span>PUBLIC SCHEDULE · IST</span>
        <Link href="/">OPERATOR CONSOLE ↗</Link>
      </footer>
    </main>
  );
}
