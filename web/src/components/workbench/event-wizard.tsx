"use client";

import { Dialog } from "@base-ui/react/dialog";
import { Plus, Trash2, CalendarPlus, X } from "lucide-react";
import { useState } from "react";
import styles from "./event-wizard.module.css";

export type WizardRoom = {
  id: string;
  name: string;
  capacity: number;
  av: boolean;
  projector: boolean;
  opens: number;
  closes?: number;
  cost: number;
};

export type WizardSession = {
  id: string;
  name: string;
  room: string;
  start: number;
  duration: number;
  people: number;
  need: string | null;
  speaker: string | null;
  resource?: string | null;
  cohort: string;
  until: number;
  pinned: boolean;
};

export type WizardEventData = {
  version: number;
  id: string;
  name: string;
  city: string;
  zone: string;
  date: string;
  offset: string;
  revision: number;
  rooms: WizardRoom[];
  sessions: WizardSession[];
  starts: number[];
  budget: number;
  volunteer: string;
  buffer: number;
  redirect_room?: string;
};

const toClock = (minutes: number) =>
  `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;

const fromClock = (value: string, fallback: number) => {
  const m = value.trim().match(/^(\d{1,2}):([0-5]\d)$/);
  if (!m) return fallback;
  const h = Number(m[1]);
  return h >= 0 && h <= 24 ? Math.min(1440, h * 60 + Number(m[2])) : fallback;
};

export function EventWizard({
  event,
  disabled,
  onApply,
}: {
  event: WizardEventData;
  disabled?: boolean;
  onApply: (next: WizardEventData) => Promise<void> | void;
}) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState(event.name);
  const [city, setCity] = useState(event.city);
  const [date, setDate] = useState(event.date);
  const [budget, setBudget] = useState(event.budget);
  const [rooms, setRooms] = useState<WizardRoom[]>(event.rooms);
  const [sessions, setSessions] = useState<WizardSession[]>(event.sessions);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  function syncFromEvent() {
    setName(event.name);
    setCity(event.city);
    setDate(event.date);
    setBudget(event.budget);
    setRooms(event.rooms.map((r) => ({ ...r })));
    setSessions(event.sessions.map((s) => ({ ...s })));
    setError(null);
  }

  function addRoom() {
    if (rooms.length >= 8) return;
    const idx = rooms.length + 1;
    setRooms([
      ...rooms,
      {
        id: `R${idx}`,
        name: `Room ${idx}`,
        capacity: 80,
        av: true,
        projector: true,
        opens: 540,
        closes: 1080,
        cost: 0,
      },
    ]);
  }

  function addSession() {
    if (sessions.length >= 12 || !rooms.length) return;
    const idx = sessions.length + 1;
    setSessions([
      ...sessions,
      {
        id: `S${idx}`,
        name: `Session ${idx}`,
        room: rooms[0].id,
        start: 600,
        duration: 60,
        people: 40,
        need: null,
        speaker: null,
        cohort: "main",
        until: 1080,
        pinned: false,
      },
    ]);
  }

  async function submit() {
    if (!name.trim()) {
      setError("Enter an event name.");
      return;
    }
    if (!rooms.length) {
      setError("Add at least one room.");
      return;
    }
    if (!sessions.length) {
      setError("Add at least one session.");
      return;
    }
    const validRoomIds = new Set(rooms.map((r) => r.id));
    if (sessions.some((s) => !validRoomIds.has(s.room))) {
      setError("Every session must belong to an existing room.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const payload: WizardEventData = {
        ...event,
        id: name
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, "-")
          .replace(/(^-|-$)/g, "") || event.id,
        name: name.trim(),
        city: city.trim() || event.city,
        date,
        budget: Math.max(0, Number(budget) || 0),
        rooms,
        sessions,
        redirect_room: validRoomIds.has(event.redirect_room ?? "")
          ? event.redirect_room
          : rooms[0].id,
      };
      await onApply(payload);
      setOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save event.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog.Root
      open={open}
      onOpenChange={(next) => {
        if (next) syncFromEvent();
        setOpen(next);
      }}
    >
      <Dialog.Trigger
        type="button"
        disabled={disabled}
        className={styles.trigger}
      >
        <CalendarPlus size={14} aria-hidden="true" /> Event wizard
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Backdrop className={styles.backdrop} />
        <Dialog.Popup className={styles.dialog}>
          <div className={styles.head}>
            <div>
              <Dialog.Title className={styles.title}>
                Create or edit event
              </Dialog.Title>
              <Dialog.Description className={styles.sub}>
                Configure rooms, capacities, and sessions directly — no JSON
                required. Saving validates through the backend and starts a
                fresh run.
              </Dialog.Description>
            </div>
            <Dialog.Close type="button" className={styles.close} aria-label="Close">
              <X size={16} aria-hidden="true" />
            </Dialog.Close>
          </div>

          <div className={styles.body}>
            <section className={styles.group}>
              <h3>Event details</h3>
              <div className={styles.grid4}>
                <label>
                  Name
                  <input
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Harbour Summit"
                  />
                </label>
                <label>
                  City
                  <input
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    placeholder="Mumbai"
                  />
                </label>
                <label>
                  Date
                  <input
                    type="date"
                    value={date}
                    onChange={(e) => setDate(e.target.value)}
                  />
                </label>
                <label>
                  Budget (paise)
                  <input
                    type="number"
                    min={0}
                    value={budget}
                    onChange={(e) => setBudget(Number(e.target.value))}
                  />
                </label>
              </div>
            </section>

            <section className={styles.group}>
              <div className={styles.groupHead}>
                <h3>Rooms ({rooms.length}/8)</h3>
                <button
                  type="button"
                  onClick={addRoom}
                  disabled={rooms.length >= 8}
                >
                  <Plus size={14} aria-hidden="true" /> Add room
                </button>
              </div>
              <div className={styles.rows}>
                <div className={styles.rowLabels} aria-hidden="true">
                  <span>Room name</span>
                  <span>Seats</span>
                  <span>Opens</span>
                  <span>AV</span>
                  <span />
                </div>
                {rooms.map((room, idx) => (
                  <div className={styles.row} key={room.id}>
                    <input
                      aria-label={`Room ${idx + 1} name`}
                      value={room.name}
                      onChange={(e) =>
                        setRooms(
                          rooms.map((r, i) =>
                            i === idx ? { ...r, name: e.target.value } : r,
                          ),
                        )
                      }
                    />
                    <input
                      aria-label={`Room ${idx + 1} capacity`}
                      type="number"
                      min={1}
                      value={room.capacity}
                      onChange={(e) =>
                        setRooms(
                          rooms.map((r, i) =>
                            i === idx
                              ? { ...r, capacity: Number(e.target.value) }
                              : r,
                          ),
                        )
                      }
                    />
                    <input
                      aria-label={`Room ${idx + 1} opens`}
                      type="text"
                      value={toClock(room.opens)}
                      onChange={(e) =>
                        setRooms(
                          rooms.map((r, i) =>
                            i === idx
                              ? { ...r, opens: fromClock(e.target.value, r.opens) }
                              : r,
                          ),
                        )
                      }
                    />
                    <label className={styles.check}>
                      <input
                        type="checkbox"
                        checked={room.av}
                        onChange={(e) =>
                          setRooms(
                            rooms.map((r, i) =>
                              i === idx ? { ...r, av: e.target.checked } : r,
                            ),
                          )
                        }
                      />
                      AV
                    </label>
                    <button
                      type="button"
                      className={styles.remove}
                      aria-label={`Remove ${room.name}`}
                      disabled={rooms.length <= 1}
                      onClick={() =>
                        setRooms(rooms.filter((_, i) => i !== idx))
                      }
                    >
                      <Trash2 size={14} aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            </section>

            <section className={styles.group}>
              <div className={styles.groupHead}>
                <h3>Sessions ({sessions.length}/12)</h3>
                <button
                  type="button"
                  onClick={addSession}
                  disabled={sessions.length >= 12}
                >
                  <Plus size={14} aria-hidden="true" /> Add session
                </button>
              </div>
              <div className={styles.rows}>
                <div className={styles.sessionLabels} aria-hidden="true">
                  <span>Session title</span>
                  <span>Room</span>
                  <span>Start</span>
                  <span>Seats</span>
                  <span>Pin</span>
                  <span />
                </div>
                {sessions.map((session, idx) => (
                  <div className={styles.sessionRow} key={session.id}>
                    <input
                      aria-label={`Session ${idx + 1} name`}
                      value={session.name}
                      onChange={(e) =>
                        setSessions(
                          sessions.map((s, i) =>
                            i === idx ? { ...s, name: e.target.value } : s,
                          ),
                        )
                      }
                    />
                    <select
                      aria-label={`Session ${idx + 1} room`}
                      value={session.room}
                      onChange={(e) =>
                        setSessions(
                          sessions.map((s, i) =>
                            i === idx ? { ...s, room: e.target.value } : s,
                          ),
                        )
                      }
                    >
                      {rooms.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.name}
                        </option>
                      ))}
                    </select>
                    <input
                      aria-label={`Session ${idx + 1} start`}
                      value={toClock(session.start)}
                      onChange={(e) =>
                        setSessions(
                          sessions.map((s, i) =>
                            i === idx
                              ? { ...s, start: fromClock(e.target.value, s.start) }
                              : s,
                          ),
                        )
                      }
                    />
                    <input
                      aria-label={`Session ${idx + 1} seats`}
                      type="number"
                      min={1}
                      value={session.people}
                      onChange={(e) =>
                        setSessions(
                          sessions.map((s, i) =>
                            i === idx
                              ? { ...s, people: Number(e.target.value) }
                              : s,
                          ),
                        )
                      }
                    />
                    <label className={styles.check}>
                      <input
                        type="checkbox"
                        checked={session.pinned}
                        onChange={(e) =>
                          setSessions(
                            sessions.map((s, i) =>
                              i === idx
                                ? { ...s, pinned: e.target.checked }
                                : s,
                            ),
                          )
                        }
                      />
                      Pin
                    </label>
                    <button
                      type="button"
                      className={styles.remove}
                      aria-label={`Remove ${session.name}`}
                      disabled={sessions.length <= 1}
                      onClick={() =>
                        setSessions(sessions.filter((_, i) => i !== idx))
                      }
                    >
                      <Trash2 size={14} aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            </section>

            {error && (
              <p className={styles.error} role="alert">
                {error}
              </p>
            )}
          </div>

          <div className={styles.foot}>
            <Dialog.Close type="button">Cancel</Dialog.Close>
            <button
              type="button"
              className={styles.primary}
              onClick={submit}
              disabled={saving}
            >
              {saving ? "Validating..." : "Validate & create run"}
            </button>
          </div>
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
