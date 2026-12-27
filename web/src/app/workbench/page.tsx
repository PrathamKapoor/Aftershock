"use client";

import {
  ArrowUpRight,
  ArrowRight,
  Check,
  TriangleAlert,
  LockKeyhole,
  Users,
  Copy,
  Clock3,
  CircleCheck,
  MapPin,
  Upload,
  CalendarDays,
  Waypoints,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import styles from "./workbench.module.css";
import { WorkbenchReset, WorkbenchSelect, WorkbenchTime } from "@/components/workbench/controls";
import { EventWizard, type WizardEventData } from "@/components/workbench/event-wizard";
import { AgentRelay } from "@/components/workbench/agent-relay";

type Session = {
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
type Closure = { room: string; start: number; end: number };
type Plan = {
  id: string;
  sessions: Session[];
  score: number[];
  changes: string[];
  digest: string;
};
type Receipt = { key: string; detail: string };
type Check = { name: string; ok: boolean; at: string; scope?: "database" | "in_process_http" };
type EventRoom = {
  id: string;
  name: string;
  capacity: number;
  av: boolean;
  projector: boolean;
  opens: number;
  closes?: number;
  cost: number;
};
type EventData = {
  version: number;
  id: string;
  name: string;
  city: string;
  zone: string;
  date: string;
  offset: string;
  revision: number;
  rooms: EventRoom[];
  sessions: Session[];
  starts: number[];
  budget: number;
  volunteer: string;
  buffer: number;
  redirect_room?: string;
};
type GraphEdge = {
  source: string;
  target: string;
  kind: string;
  label: string;
};
type Witness = { reason: string; closures: Closure[]; plan: Plan | null };
type JournalEvent = {
  seq: number;
  revision?: number;
  at?: string;
  source?: string;
  action?: string;
  status?: string;
  detail: string;
  reason?: string;
};
type State = {
  selected?: string;
  published?: boolean;
  id: string;
  token: string;
  revision: number;
  event: EventData;
  closures: Closure[];
  status: string;
  plans: Plan[];
  reasons: string[];
  paths: string[][];
  receipts: Receipt[];
  checks: Check[];
  trace: string[];
  mode: "manual" | "live";
  objective?: "fewest" | "time" | "cost";
  graph?: GraphEdge[];
  witnesses?: Witness[];
  recommended?: string | null;
  agent?: {
    incident?: string;
    observations?: {
      id: string;
      tool: string;
      summary: string;
      plans?: { id: string; score?: number[] }[];
    }[];
    next_action?: string;
    budget?: {
      requests?: number;
      request_limit?: number;
      model_turns?: number;
      simulations?: number;
      maximum?: number;
    };
    reason?: string;
  };
  event_version?: number;
};
type ApiError = { detail: string };

const time = (minutes: number) =>
  `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
const exampleIncident = (event: EventData) =>
  event.id === "harbour"
    ? "Auditorium A is closed from 10 to 2. The keynote speaker leaves at 12:30. No extra budget."
    : `${event.rooms.find((room) => room.id === event.redirect_room)?.name ?? event.rooms[0]?.name ?? "The room"} is closed from ${time(event.sessions[0]?.start ?? 600)} to ${time((event.sessions[0]?.start ?? 600) + 135)}.`;
function exampleClosure(event: EventData): Closure {
  const first =
    event.sessions.find((s) => s.room === event.redirect_room) ??
    event.sessions[0];
  return {
    room: first.room,
    start: first.start,
    end: Math.min(
      1439,
      first.start +
        Math.max(first.duration, event.id === "harbour" ? 240 : 135),
    ),
  };
}

class ApiFailure extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "content-type": "application/json", ...init?.headers },
  });
  const value: unknown = await response.json().catch(() => ({}));
  if (!response.ok)
    throw new ApiFailure(
      (value as ApiError).detail ?? `Request failed (${response.status})`,
      response.status,
    );
  return value as T;
}

function focusDecision() {
  const decision = document.getElementById("workbench-decision");
  if (!decision) return;
  decision.scrollIntoView({
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
      ? "auto"
      : "smooth",
    block: "start",
  });
  decision.focus({ preventScroll: true });
}

export default function Home() {
  const [state, setState] = useState<State | null>(null);
  const stateId = state?.id;
  const [simulation, setSimulation] = useState<State | null>(null);
  const [objective, setObjective] = useState<"fewest" | "time" | "cost">(
    "fewest",
  );
  const [journal, setJournal] = useState<JournalEvent[]>([]);
  const [journalStatus, setJournalStatus] = useState<
    "connecting" | "connected" | "retrying"
  >("connecting");
  const [journalRetries, setJournalRetries] = useState(0);
  const journalCursor = useRef(0);
  const [pendingIncident, setPendingIncident] = useState<Record<
    string,
    unknown
  > | null>(null);
  const [editorText, setEditorText] = useState("");
  const [importPreview, setImportPreview] = useState<{
    event: EventData;
    digest: string;
  } | null>(null);
  const [importMessage, setImportMessage] = useState("");
  const [roomsCsv, setRoomsCsv] = useState("");
  const [sessionsCsv, setSessionsCsv] = useState("");
  const [temporary, setTemporary] = useState(false);
  const [extra, setExtra] = useState(false);
  const [liveAvailable, setLiveAvailable] = useState(false);
  const [configuredModel, setConfiguredModel] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [incidentText, setIncidentText] = useState(
    "Auditorium A is closed from 10 to 2. The keynote speaker leaves at 12:30. No extra budget.",
  );

  const [proposalView, setProposalView] = useState<"before" | "proposed">(
    "proposed",
  );
  const [starting, setStarting] = useState(true);

  const [dirty, edit] = useState(false);
  const [choice, pick] = useState("");
  const [focusId, setFocusId] = useState("");
  const [pause, hold] = useState(false);
  const [room, setRoom] = useState("A");
  const [start, from] = useState("10:00");
  const [end, until] = useState("14:00");
  const [useText, toggle] = useState(false);
  const [both, closeBoth] = useState(true);
  const [customFaultChoice, setCustomFaultChoice] = useState("");
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const config = await json<{
          live: boolean;
          temporary?: boolean;
          model?: string | null;
        }>(
          "/api/v1/config",
        );
        if (active) {
          setLiveAvailable(config.live);
          toggle(config.live);
          setTemporary(!!config.temporary);
          setConfiguredModel(config.model ?? null);
        }
      } catch {
        if (active) setLiveAvailable(false);
      }
      try {
        const saved = window.sessionStorage.getItem("aftershock-run-id");
        if (saved) {
          try {
            const restored = await json<State>(
              `/api/v1/runs/${encodeURIComponent(saved)}`,
            );
            if (active) {
              setState(restored);
              setIncidentText(exampleIncident(restored.event));
              setObjective(restored.objective ?? "fewest");
              setEditorText(JSON.stringify(restored.event, null, 2));
              const first = restored.closures[0];
              const initial = first ?? exampleClosure(restored.event);
              setRoom(initial.room);
              from(time(initial.start));
              until(time(initial.end));
              setStarting(false);
              return;
            }
          } catch (error) {
            if (!(error instanceof ApiFailure) || error.status !== 404)
              throw error;
            window.sessionStorage.removeItem("aftershock-run-id");
          }
        }
        const created = await json<State>("/api/v1/runs", {
          method: "POST",
          body: "{}",
        });
        window.sessionStorage.setItem("aftershock-run-id", created.id);
        if (active) {
          const initial = exampleClosure(created.event);
          setState(created);
          setRoom(initial.room);
          from(time(initial.start));
          until(time(initial.end));
          setObjective(created.objective ?? "fewest");
          setEditorText(JSON.stringify(created.event, null, 2));
          setIncidentText(exampleIncident(created.event));
        }
      } catch (error) {
        if (active)
          setMessage(
            error instanceof Error
              ? error.message
              : "Could not start an incident run.",
          );
      } finally {
        if (active) setStarting(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!stateId || new URLSearchParams(window.location.search).get("demo") !== "1")
      return;
    const frame = window.requestAnimationFrame(() => {
      const composer = document.getElementById("incident-composer");
      composer?.scrollIntoView({ block: "start", behavior: "auto" });
      const firstField = composer?.querySelector<HTMLElement>(
        '[aria-label="Incident note"], [aria-label="Closed room"]',
      );
      firstField?.focus({ preventScroll: true });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [stateId]);

  useEffect(() => {
    if (!state?.id) return;
    let active = true;
    let timer = 0;
    let backoff = 1800;
    const poll = async () => {
      try {
        const result = await json<{ events: JournalEvent[] }>(
          `/api/v1/runs/${encodeURIComponent(state.id)}/events?after=${journalCursor.current}`,
        );
        if (!active) return;
        const fresh = result.events
          .filter((entry) => entry.seq > journalCursor.current)
          .sort((a, b) => a.seq - b.seq);
        if (fresh.length) {
          journalCursor.current = fresh[fresh.length - 1].seq;
          setJournal((previous) =>
            [
              ...previous,
              ...fresh.filter(
                (item) => !previous.some((saved) => saved.seq === item.seq),
              ),
            ].slice(-80),
          );
        }
        backoff = 1800;
        setJournalRetries(0);
        setJournalStatus("connected");
      } catch {
        if (!active) return;
        backoff = Math.min(30000, Math.round(backoff * 1.8));
        setJournalRetries((count) => count + 1);
        setJournalStatus("retrying");
      }
      if (active) timer = window.setTimeout(() => void poll(), backoff);
    };
    void poll();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [state?.id]);

  const act = useCallback(async (work: () => Promise<State>) => {
    setBusy(true);
    setMessage("");
    try {
      const next = await work();
      setState(next);
      if (next.status === "ready" || next.status === "paused") {
        window.requestAnimationFrame(() => focusDecision());
      }
      setExtra(false);
      setFocusId("");
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Unexpected service error",
      );
    } finally {
      setBusy(false);
    }
  }, []);

  if (!state)
    return (
      <main className={`${styles.shell} loading ${styles.loading}`}>
        <div className={styles.skeletonBar} aria-hidden="true" />
        <div className={styles.skeletonBody}>
          <h1>Aftershock</h1>
          {starting ? (
            <div className={styles.skeletonGroup} role="status" aria-live="polite">
              <p className={styles.skeletonNote}>Loading Harbour Summit workspace…</p>
              <div className={styles.skeletonStrip} />
              <div className={styles.skeletonGrid}>
                <div className={styles.skeletonBlock} />
                <div className={styles.skeletonSide} />
              </div>
            </div>
          ) : (
            <>
              <p>{message}</p>
              <button onClick={() => window.location.reload()}>Reconnect</button>
            </>
          )}
        </div>
      </main>
    );
  const shown = simulation ?? state;
  const { event, plans, closures, status, receipts, revision } = shown;
  const rooms = Object.fromEntries(event.rooms.map((r) => [r.id, r.name]));
  const harbour =
    event.id === "harbour" && ["A", "B", "D"].every((id) => id in rooms);
  const redirected = receipts.some((r) => r.key === "redirect");
  const redirectNeeded = closures.some((c) => c.room === event.redirect_room);
  const paused = status === "paused",
    ready = status === "ready" && !shown.published,
    verified = status === "verified";
  const blocked = status === "infeasible" || status === "unknown";
  const plan =
    plans.find((p) => p.id === (shown.selected || choice)) ||
    plans.find((p) => p.id === shown.recommended) ||
    plans[0];
  const preview = !!plan && (paused || ready) && proposalView === "proposed";
  const sessions = preview ? plan.sessions : event.sessions;
  const target =
    plan?.sessions.find((session) => plan.changes.includes(session.id)) ??
    plan?.sessions[0] ??
    event.sessions[0];
  const targetLabel = !harbour
    ? target?.name
    : target?.id === "K"
      ? "keynote"
      : target?.id === "W"
        ? "workshop"
        : target?.name;
  const secondStart = harbour ? 660 : target.start;
  const secondEnd = harbour ? 720 : secondStart + target.duration;
  const candidateFaultRooms = event.rooms.filter(
    (candidate) => candidate.id !== event.redirect_room,
  );
  const faultOptions = harbour
    ? [
        { value: "D", rooms: ["D"], label: rooms.D + " only" },
        { value: "DB", rooms: ["D", "B"], label: rooms.D + " + " + rooms.B },
      ]
    : Array.from(
        { length: 2 ** candidateFaultRooms.length - 1 },
        (_, index) => index + 1,
      ).map((mask) => {
        const selectedRooms = candidateFaultRooms.filter((_, index) =>
          Boolean(mask & (1 << index)),
        );
        return {
          value: selectedRooms.map((candidate) => candidate.id).join("|"),
          rooms: selectedRooms.map((candidate) => candidate.id),
          label: selectedRooms.map((candidate) => candidate.name).join(" + "),
        };
      });
  const selectedFaultOption =
    faultOptions.find(
      (option) =>
        option.value === (harbour ? (both ? "DB" : "D") : customFaultChoice),
    ) ??
    faultOptions.find(
      (opt) => opt.rooms.length === 1 && opt.rooms[0] === target.room,
    ) ??
    faultOptions[0];
  const publicUrl = "/attendee/?token=" + encodeURIComponent(state.token);
  function send(action: string, data: object = {}) {
    if (action === "incidents")
      setPendingIncident(data as Record<string, unknown>);
    return act(async () => {
      const next = await json<State>(
        "/api/v1/runs/" + state!.id + "/" + action,
        { method: "POST", body: JSON.stringify({ revision, ...data }) },
      );
      if (next.closures.length && action !== "reset") {
        const c = next.closures[0];
        setRoom(c.room);
        from(time(c.start));
        until(time(c.end));
      }
      if (next.mode === "manual" && action === "incidents") toggle(false);
      setObjective(next.objective ?? "fewest");
      if (action === "reset") {
        toggle(false);
        closeBoth(true);
        const fresh = exampleClosure(next.event);
        setRoom(fresh.room);
        from(time(fresh.start));
        until(time(fresh.end));
        setIncidentText(exampleIncident(next.event));
        setEditorText(JSON.stringify(next.event, null, 2));
      }
      setSimulation(null);
      setPendingIncident(null);
      setImportPreview(null);
      edit(false);
      pick(next.selected || "");
      hold(false);
      setProposalView("proposed");
      return next;
    });
  }
  const approve = () =>
    send("approve", {
      plan_id: plan.id,
      digest: plan.digest,
      effects: ["redirect", "reserve", "publish", "outbox"],
      key: "move-" + revision + "-" + plan.digest.slice(0, 10),
      pause: pause && !paused,
    });
  const minutes = (v: string) =>
    Number(v.slice(0, 2)) * 60 + Number(v.slice(3));
  const closureDraft = () =>
    extra
      ? [...state.closures, { room, start: minutes(start), end: minutes(end) }]
      : [
          { room, start: minutes(start), end: minutes(end) },
          ...state.closures.slice(1),
        ];
  const incidentDraft = () =>
    useText
      ? { text: incidentText, objective }
      : { closures: closureDraft(), objective };
  const analyze = () => send("incidents", incidentDraft());
  const runSimulation = async () => {
    setBusy(true);
    setMessage("");
    try {
      const preview = await json<State>(
        `/api/v1/runs/${encodeURIComponent(state.id)}/simulate`,
        {
          method: "POST",
          body: JSON.stringify({
            revision: state.revision,
            closures: closureDraft(),
            objective,
          }),
        },
      );
      setSimulation(preview);
      pick(preview.recommended ?? preview.plans[0]?.id ?? "");
      setProposalView("proposed");
      setMessage("");
      edit(false);
      window.requestAnimationFrame(() => focusDecision());
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Simulation unavailable.",
      );
    } finally {
      setBusy(false);
    }
  };
  const applyPreview = () =>
    send(
      "incidents",
      simulation
        ? { closures: simulation.closures, objective }
        : incidentDraft(),
    );
  const confirmConstraintChanges = async () => {
    if (!pendingIncident) return;
    const body = { ...pendingIncident, confirm_constraints: true };
    setBusy(true);
    try {
      const next = await json<State>(
        `/api/v1/runs/${encodeURIComponent(state.id)}/incidents`,
        {
          method: "POST",
          body: JSON.stringify({ revision: state.revision, ...body }),
        },
      );
      setState(next);
      setSimulation(null);
      setPendingIncident(null);
      setMessage("");
      pick(next.selected ?? "");
      edit(false);
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Confirmed constraints could not be applied.",
      );
      if (!(
        error instanceof ApiFailure &&
        error.status === 422 &&
        error.message.startsWith("Confirm changes:")
      ))
        setPendingIncident(null);
    } finally {
      setBusy(false);
    }
  };
  const previewEvent = async () => {
    setImportMessage("");
    setImportPreview(null);
    try {
      const draft = JSON.parse(editorText) as EventData;
      const preview = await json<{ event: EventData; digest: string }>(
        `/api/v1/runs/${encodeURIComponent(state.id)}/import-preview`,
        {
          method: "POST",
          body: JSON.stringify({ revision: state.revision, event: draft }),
        },
      );
      setImportPreview(preview);
      setImportMessage(
        "Preview is isolated. Confirm to create a new run and public token.",
      );
    } catch (error) {
      setImportMessage(
        error instanceof Error
          ? error.message
          : "Event JSON could not be previewed.",
      );
    }
  };
  const loadExample = async (exampleId: "harbour" | "tidal") => {
    setImportMessage("");
    setImportPreview(null);
    try {
      const example = await json<EventData>(`/api/v1/examples/${exampleId}`);
      setImportPreview(null);
      setEditorText(JSON.stringify(example, null, 2));
    } catch (error) {
      setImportMessage(
        error instanceof Error
          ? error.message
          : "Example event is unavailable.",
      );
    }
  };
  const previewCsv = async () => {
    setImportMessage("");
    setImportPreview(null);
    try {
      const draft = JSON.parse(editorText) as EventData;
      const metadata = Object.fromEntries(
        Object.entries(draft).filter(
          ([k]) => !["rooms", "sessions"].includes(k),
        ),
      );
      const preview = await json<{ event: EventData; digest: string }>(
        `/api/v1/runs/${encodeURIComponent(state.id)}/import-preview`,
        {
          method: "POST",
          body: JSON.stringify({
            revision: state.revision,
            event: metadata,
            rooms_csv: roomsCsv,
            sessions_csv: sessionsCsv,
          }),
        },
      );
      setImportPreview(preview);
      setImportMessage(
        "CSV preview is isolated. Confirm to create a new run and public token.",
      );
    } catch (error) {
      setImportMessage(
        error instanceof Error
          ? error.message
          : "CSV files could not be previewed.",
      );
    }
  };
  const draft: Partial<EventData> = (() => {
    try {
      const parsed = JSON.parse(editorText);
      return parsed && typeof parsed === "object" && !Array.isArray(parsed)
        ? parsed
        : {};
    } catch {
      return {};
    }
  })();
  function updateDraft(changes: Partial<EventData>) {
    setEditorText(JSON.stringify({ ...draft, ...changes }, null, 2));
    setImportPreview(null);
    setImportMessage("");
  }
  const confirmImport = async () => {
    if (!importPreview) return;
    setBusy(true);
    setImportMessage("");
    try {
      const next = await json<State>(
        `/api/v1/runs/${encodeURIComponent(state.id)}/import`,
        {
          method: "POST",
          body: JSON.stringify({
            revision: state.revision,
            event: importPreview.event,
            digest: importPreview.digest,
          }),
        },
      );
      window.sessionStorage.setItem("aftershock-run-id", next.id);
      setExtra(false);
      setFocusId("");
      setState(next);
      edit(false);
      hold(false);
      toggle(false);
      setMessage("");
      setCustomFaultChoice("");
      pick("");
      setSimulation(null);
      setJournal([]);
      journalCursor.current = 0;
      const initial = exampleClosure(next.event);
      setRoom(initial.room);
      from(time(initial.start));
      until(time(initial.end));
      setEditorText(JSON.stringify(next.event, null, 2));
      setObjective(next.objective ?? "fewest");
      setIncidentText(exampleIncident(next.event));
      setImportPreview(null);
      document
        .querySelector<HTMLDetailsElement>(".event-editor")
        ?.removeAttribute("open");
      window.scrollTo(0, 0);
      setImportMessage(
        "Imported event confirmed. New event and attendee link are active.",
      );
    } catch (error) {
      setImportMessage(
        error instanceof Error
          ? error.message
          : "Import could not be confirmed.",
      );
    } finally {
      setBusy(false);
    }
  };
  const applyWizardEvent = async (draft: WizardEventData) => {
    const preview = await json<{ event: EventData; digest: string }>(
      `/api/v1/runs/${encodeURIComponent(state.id)}/import-preview`,
      {
        method: "POST",
        body: JSON.stringify({ revision: state.revision, event: draft }),
      },
    );
    const next = await json<State>(
      `/api/v1/runs/${encodeURIComponent(state.id)}/import`,
      {
        method: "POST",
        body: JSON.stringify({
          revision: state.revision,
          event: preview.event,
          digest: preview.digest,
        }),
      },
    );
    window.sessionStorage.setItem("aftershock-run-id", next.id);
    setExtra(false);
    setFocusId("");
    setState(next);
    edit(false);
    hold(false);
    toggle(false);
    setMessage("");
    setCustomFaultChoice("");
    pick("");
    setSimulation(null);
    setJournal([]);
    journalCursor.current = 0;
    const initial = exampleClosure(next.event);
    setRoom(initial.room);
    from(time(initial.start));
    until(time(initial.end));
    setEditorText(JSON.stringify(next.event, null, 2));
    setObjective(next.objective ?? "fewest");
    setIncidentText(exampleIncident(next.event));
    setImportPreview(null);
    setImportMessage("Event created from wizard. New event and attendee link are active.");
  };
  const disrupt = () =>
    send("faults", {
      closures: (selectedFaultOption?.rooms ?? []).map((room) => ({
        room,
        start: secondStart,
        end: secondEnd,
      })),
    });
  const headline = paused
    ? "Reservation on hold"
    : verified
      ? "Internal schedule checks passed"
      : blocked
        ? status === "unknown"
          ? "More information needed"
          : "No feasible room"
        : ready
          ? redirected
            ? "A new approval is needed"
            : "Choose a repair"
          : status === "failed"
            ? "Verification failed"
            : "Event schedule";
  const mainAction = busy
    ? useText && liveAvailable
      ? "Investigating…"
      : "Finding repairs…"
    : paused
      ? "Replan with closures"
      : simulation && target
        ? "Apply preview before approval"
        : ready && target
          ? pause
            ? "Approve & pause"
            : `Move ${targetLabel} to ${target.room} · ${time(target.start)}`
          : verified || status === "failed"
            ? "Check again"
            : useText && liveAvailable
              ? "Investigate incident"
              : "Find repairs";
  const subtitle = paused
    ? "Redirect recorded. " +
      (target ? rooms[target.room] + " at " + time(target.start) : "The room") +
      " is not reserved yet."
    : ready
      ? redirected
        ? "The previous approval is stale. The volunteer stays assigned."
        : "Review the room changes before approving."
      : blocked
        ? "No changes published. All completed actions remain in place."
        : verified
          ? "Attendee schedule, calendar and sandbox records match."
          : "Report a closure, review the repair, then approve it. Attendee records change only after approval.";
  const eventRooms = event.rooms;
  const primarySession = event.sessions[0];
  const lateOpening = event.rooms.find(
    (candidate) => candidate.opens > Math.min(...event.starts),
  );
  const pinnedSession = event.sessions.find((session) => session.pinned);
  const linkedResource = event.sessions.find((session) => session.resource);
  const allTimes = [
    ...sessions.flatMap((s) => [s.start, s.start + s.duration]),
    ...event.sessions.flatMap((session) => [
      session.start,
      session.start + session.duration,
    ]),
    ...closures.flatMap((closure) => [closure.start, closure.end]),
  ];
  const timelineStart = allTimes.length
    ? Math.min(...allTimes)
    : Math.min(...event.starts);
  const timelineEnd = allTimes.length
    ? Math.max(...allTimes)
    : timelineStart + 240;
  const timelineSpan = Math.max(60, timelineEnd - timelineStart);
  const divisions =
    [5, 4, 3, 2, 1].find(
      (n) => timelineSpan / n >= 45 && (timelineSpan / n) % 5 === 0,
    ) ?? 3;
  const axisMarks = Array.from(
    { length: divisions + 1 },
    (_, i) => timelineStart + Math.round((i * timelineSpan) / divisions),
  );
  const position = (minutes: number) =>
    `${((minutes - timelineStart) / timelineSpan) * 100}%`;
  const extent = (minutes: number) => `${(minutes / timelineSpan) * 100}%`;
  const action = (
    <button
      className="primary"
      disabled={
        busy ||
        (ready && dirty) ||
        (!paused && !state.published && !useText && (!start || !end))
      }
      onClick={
        simulation
          ? applyPreview
          : paused
            ? disrupt
            : ready
              ? approve
              : verified || status === "failed"
                ? () => send("verify")
                : analyze
      }
    >
      {mainAction} <ArrowRight size={18} />
    </button>
  );
  const sessionName = (id: string) =>
    event.sessions.find((s) => s.id === id)?.name;
  const reveal = (id: string) => {
    setFocusId(id);
    const details = document.querySelector<HTMLDetailsElement>("#connections");
    if (details) {
      details.open = true;
      details.querySelector("summary")?.focus();
      details.scrollIntoView({ block: "start" });
    }
  };
  const focusGraphNode = (node: string) => {
    const session = event.sessions.find(
      (item) => item.id === node || item.name === node,
    );
    const room = eventRooms.find(
      (item) =>
        item.id === node || item.name === node || "Room " + item.id === node,
    );
    const linkedSession =
      session ??
      (room ? event.sessions.find((item) => item.room === room.id) : undefined);
    const isMobile = document.querySelector<HTMLElement>(".agendaMobile")?.offsetWidth !== 0;
    const element = linkedSession
      ? document.getElementById(
          `${isMobile ? "agenda-session" : "session"}-${linkedSession.id}`,
        )
      : room
        ? document.getElementById(`room-${room.id}`)
        : null;
    element?.focus();
    element?.scrollIntoView({
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "auto"
        : "smooth",
      block: "center",
    });
  };
  function invalidateIncidentDraft() {
    if (paused) return;
    edit(true);
    setPendingIncident(null);
    setMessage("");
    setSimulation(null);
  }
  return (
    <main className={styles.shell}>
      <header className={`bar ${styles.header}`}>
        <div className="brand">
          <svg
            viewBox="0 0 40 28"
            width="38"
            fill="none"
            stroke="currentColor"
            strokeWidth="4"
          >
            <path d="M1 24H7L18 4L23 13M14 24L20 14L26 24H39M25 4L36 24" />
          </svg>
          Aftershock
        </div>
        <div className="event">
          {event.name} <span>/</span> {event.city} <span>{event.zone}</span>
        </div>
        <nav>
          <button
            className="open-editor"
            onClick={() => {
              const el =
                document.querySelector<HTMLDetailsElement>(".event-editor");
              if (el) {
                el.open = true;
                el.scrollIntoView({ block: "start" });
                el.querySelector("summary")?.focus();
              }
            }}
          >
            Events
          </button>
          <WorkbenchReset
            disabled={busy}
            onConfirm={() => {
              setSimulation(null);
              void send("reset");
            }}
          />
          <a href={publicUrl} target="_blank" rel="noreferrer">
            Attendee view <ArrowUpRight />
          </a>
          <button
            aria-label="Copy attendee link"
            title="Copy attendee link"
            onClick={() =>
              navigator.clipboard
                ? navigator.clipboard
                    .writeText(location.origin + publicUrl)
                    .then(
                      () => setMessage("Attendee link copied."),
                      () => setMessage(location.origin + publicUrl),
                    )
                : setMessage(location.origin + publicUrl)
            }
          >
            <Copy />
          </button>
        </nav>
      </header>
      <div className={`desk ${styles.content}`} data-status={status}>
        <section className={`intro ${styles.heading}`}>
          <div className="titles">
            <div className="eyeline">
              <span>Event schedule</span>
              <span className="hero-event">{event.name} · {event.city}</span>
            </div>
            <h1 aria-live="polite">
              {headline === "Event schedule"
                ? "Recovery workspace"
                : headline}
            </h1>
            <p>
              {headline === "Event schedule"
                ? "Describe the disruption, review a safe repair, then approve the change before attendees see it."
                : subtitle}
            </p>
          </div>
          <div className="hero-side">
            <EventWizard
              event={state.event}
              disabled={busy}
              onApply={applyWizardEvent}
            />
            <div className="mode" data-live={shown.mode === "live"}>
              <span className="mode-light" aria-hidden="true" />
              <span className="mode-copy">
                <b>
                  {shown.mode === "live"
                    ? "Live AI investigation"
                    : liveAvailable
                      ? "Live model configured"
                      : "Manual repair mode"}
                </b>
                <small>
                  {configuredModel
                    ? configuredModel
                    : temporary
                      ? "Temporary rehearsal"
                      : "Approval before publication"}
                  {" · "}Revision {revision}
                </small>
              </span>
            </div>
          </div>
        </section>
        <section
          className={`strip ${styles.composer}`}
          id="incident-composer"
          tabIndex={-1}
          onChange={invalidateIncidentDraft}
        >
          {paused ? (
            <>
              <div className="notice">
                <TriangleAlert /> Second closure · {time(secondStart)}–
                {time(secondEnd)}
              </div>
              <WorkbenchSelect
                label="Additional closures"
                value={
                  harbour
                    ? both
                      ? "DB"
                      : "D"
                    : (selectedFaultOption?.value ?? "")
                }
                options={faultOptions.map((option) => ({
                  value: option.value,
                  label: option.label,
                }))}
                onChange={(value) => {
                  invalidateIncidentDraft();
                  if (harbour) closeBoth(value === "DB");
                  else setCustomFaultChoice(value);
                }}
                disabled={busy}
              />
              <button onClick={approve} disabled={busy}>
                Continue original plan
              </button>
              {action}
            </>
          ) : (
            <>
              <div className="notice">
                <TriangleAlert /> {useText ? "What changed?" : "Room closure"}
              </div>
              {useText ? (
                <input
                  aria-label="Incident note"
                  className="note"
                  value={incidentText}
                  onChange={(e) => setIncidentText(e.target.value)}
                />
              ) : (
                <>
                  <WorkbenchSelect
                    label="Closed room"
                    value={room}
                    options={eventRooms.map(({ id, name, capacity, av, projector }) => ({
                      value: id,
                      label: name,
                      detail: `${capacity} seats · ${av ? "AV" : projector ? "Projector" : "No equipment"}`,
                    }))}
                    onChange={(value) => {
                      invalidateIncidentDraft();
                      setRoom(value);
                    }}
                    disabled={busy}
                  />
                  <WorkbenchTime
                    label="From"
                    value={start}
                    onChange={(value) => {
                      invalidateIncidentDraft();
                      from(value);
                    }}
                    disabled={busy}
                  />
                  <WorkbenchTime
                    label="Until"
                    value={end}
                    onChange={(value) => {
                      invalidateIncidentDraft();
                      until(value);
                    }}
                    allowMidnight
                    disabled={busy}
                  />
                </>
              )}
              {liveAvailable && (
                <button
                  onClick={() => {
                    edit(true);
                    toggle(!useText);
                  }}
                >
                  {useText ? "Use structured fields" : "Describe incident"}
                </button>
              )}
              {!useText && (
                <>
                  <WorkbenchSelect
                    label="Planning objective"
                    value={objective}
                    options={[
                      { value: "fewest", label: "Fewest moves", detail: "Prefer fewer changed sessions" },
                      { value: "time", label: "Keep start times", detail: "Prefer the smallest schedule shifts" },
                      { value: "cost", label: "Lowest extra cost", detail: "Prefer the lowest room cost" },
                    ]}
                    onChange={(value) => {
                      invalidateIncidentDraft();
                      setObjective(value as "fewest" | "time" | "cost");
                    }}
                    disabled={busy}
                  />
                  <button onClick={runSimulation} disabled={busy}>
                    Simulate only
                  </button>
                </>
              )}
              {simulation && (
                <button
                  onClick={() => {
                    setExtra(false);
                    setSimulation(null);
                    setObjective(state.objective ?? "fewest");
                    pick(state.selected ?? "");
                    const c = state.closures[0] ?? exampleClosure(event);
                    setRoom(c.room);
                    from(time(c.start));
                    until(time(c.end));
                  }}
                >
                  Undo simulation
                </button>
              )}
              {!simulation && state.closures.length > 0 && !useText && (
                <button
                  disabled={busy}
                  onClick={() => {
                    edit(true);
                    setExtra(!extra);
                  }}
                >
                  {extra ? "Adding closure · cancel" : "Add closure"}
                </button>
              )}
              {dirty && (
                <button
                  onClick={() => {
                    const current = state.closures[0] ?? exampleClosure(event);
                    setRoom(current.room);
                    from(time(current.start));
                    until(time(current.end));
                    setExtra(false);
                    setObjective(state.objective ?? "fewest");
                    edit(false);
                  }}
                >
                  Undo edits
                </button>
              )}
              {simulation ? (
                <span className="preview-note">Preview only · no writes</span>
              ) : ready || state.published ? (
                <button onClick={analyze} disabled={busy}>
                  Recalculate <ArrowRight />
                </button>
              ) : (
                action
              )}
            </>
          )}
        </section>
        {closures.length > 0 &&
          (closures.length > 1 || state.mode === "live") && (
            <div className="applied">
              <b>{dirty ? "Last analysis" : "Closures in this plan"}</b>
              {closures.map((c, i) => (
                <span key={i}>
                  {rooms[c.room]} · {time(c.start)}–{time(c.end)}
                </span>
              ))}
            </div>
          )}
        {dirty && ready && (
          <p className="notice">
            {extra
              ? "Choose another room and interval. Simulate to test both closures without writing."
              : useText
                ? "A new note replaces the entire closure list."
                : "Recalculate to apply the first closure. Other closures are retained."}
          </p>
        )}
        {message && (
          <div className="alert" role="status">
            {message}{" "}
            {message.startsWith("Confirm changes:") && pendingIncident && (
              <button onClick={confirmConstraintChanges}>
                Confirm constraints and recalculate
              </button>
            )}{" "}
            {!message.startsWith("Confirm changes:") && (
              <button onClick={() => location.reload()}>Refresh</button>
            )}
          </div>
        )}
        {temporary && (
          <p className="notice">
            Temporary demo. Instance restarts can clear runs and attendee links.
            Export your event before leaving.
          </p>
        )}
        <AgentRelay
          hasClosures={closures.length > 0}
          busy={busy}
          ready={ready}
          paused={paused}
          redirected={redirected}
          verified={verified}
          blocked={blocked}
        />
        <div
          className={`workspace ${styles.layout}`}
          data-state={
            paused
              ? "paused"
              : ready
                ? "decision"
                : verified
                  ? "verified"
                  : blocked
                    ? "blocked"
                    : "ready"
          }
        >
          <section className={`board ${styles.schedule}`}>
            <div className="boardhead">
              <h2>
                <CalendarDays /> Room schedule
              </h2>
              {ready || paused ? (
                <div className="switch">
                  {(["before", "proposed"] as const).map((v) => (
                    <button
                      key={v}
                      aria-pressed={proposalView === v}
                      onClick={() => setProposalView(v)}
                    >
                      {v}
                    </button>
                  ))}
                </div>
              ) : (
                <span className="meta">
                  {event.date} · {event.zone}
                </span>
              )}
            </div>
            {state.mode === "live" && shown.trace.length > 0 && (
              <div className="evidence">
                {shown.trace
                  .filter(
                    (t) => t.startsWith("Read-only") || t.includes("validated"),
                  )
                  .join(" · ")}
              </div>
            )}
            <div className="grid">
              <div className="axis">
                <span>Venue</span>
                <div>
                  {axisMarks.map((m) => (
                    <b key={m}>{time(m)}</b>
                  ))}
                </div>
              </div>
              {eventRooms.map(
                ({ id, name, capacity, av, projector, opens }) => (
                  <div className="line" key={id}>
                    <div
                      className="venue"
                      id={`room-${id}`}
                      data-id={id.slice(0, 2)}
                      title={id}
                      tabIndex={-1}
                    >
                      <strong>{name}</strong>
                      <small>{`${capacity} seats · ${[av && "AV", !av && projector && "projector"].filter(Boolean).join(" · ") || "no equipment"}`}</small>
                    </div>
                    <div
                      className="track"
                      data-room={id}
                      style={{
                        backgroundSize: `${100 / Math.max(1, axisMarks.length - 1)}% 100%`,
                      }}
                    >
                      {opens > timelineStart && (
                        <div
                          className="locked"
                          style={{
                            left: "0",
                            width: position(Math.min(opens, timelineEnd)),
                          }}
                        >
                          <LockKeyhole /> Opens {time(opens)}
                        </div>
                      )}
                      {closures
                        .filter(
                          (c) =>
                            c.room === id &&
                            c.end > timelineStart &&
                            c.start < timelineEnd,
                        )
                        .map((c, i) => (
                          <div
                            key={i}
                            className="closed"
                            style={{
                              left: position(Math.max(c.start, timelineStart)),
                              width: extent(
                                Math.min(timelineEnd, c.end) -
                                  Math.max(c.start, timelineStart),
                              ),
                            }}
                          >
                            Closed
                          </div>
                        ))}
                      {sessions
                        .filter((s) => s.room === id)
                        .map((s) => (
                          <div
                            id={`session-${s.id}`}
                            role={shown.graph?.length ? "button" : undefined}
                            onClick={() => reveal(s.id)}
                            onKeyDown={(e) => {
                              if (e.key === "Enter" || e.key === " ") {
                                e.preventDefault();
                                reveal(s.id);
                              }
                            }}
                            tabIndex={0}
                            aria-label={`${s.name}, ${name}, ${time(s.start)} for ${s.duration} minutes, ${s.people} people${s.pinned ? ", retained pinned session" : ""}`}
                            key={s.id}
                            className={
                              "slot " +
                              (s.pinned
                                ? "pinned"
                                : preview && plan.changes.includes(s.id)
                                  ? "moved"
                                  : closures.some(
                                        (c) =>
                                          c.room === id &&
                                          c.start < s.start + s.duration &&
                                          c.end > s.start,
                                      )
                                    ? "conflict"
                                    : "")
                            }
                            style={{
                              left: position(s.start),
                              width: extent(s.duration),
                            }}
                          >
                            <strong>
                              {s.pinned ? (
                                <LockKeyhole />
                              ) : preview && plan.changes.includes(s.id) ? (
                                <ArrowRight />
                              ) : null}
                              {s.name}
                            </strong>
                            <small>
                              {time(s.start)} · {s.people} seats
                            </small>
                          </div>
                        ))}
                    </div>
                  </div>
                ),
              )}
            </div>
            <div className="agendaMobile">
              {[...sessions]
                .sort((a, b) => a.start - b.start)
                .map((s) => (
                  <div
                    id={`agenda-session-${s.id}`}
                    role={shown.graph?.length ? "button" : undefined}
                    onClick={() => reveal(s.id)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        reveal(s.id);
                      }
                    }}
                    tabIndex={0}
                    aria-label={`${s.name}, ${rooms[s.room] ?? s.room}, ${time(s.start)}, ${s.people} people`}
                    key={s.id}
                    className={
                      preview && plan.changes.includes(s.id)
                        ? "mobileMoved"
                        : ""
                    }
                  >
                    <b>{time(s.start)}</b>
                    <div>
                      {s.name}
                      <small>
                        {rooms[s.room] ?? s.room} · {s.people} seats
                      </small>
                    </div>
                    {s.pinned ? (
                      <LockKeyhole />
                    ) : preview && plan.changes.includes(s.id) ? (
                      <ArrowRight />
                    ) : null}
                  </div>
                ))}
            </div>
            {preview && (
              <div className="paths">
                {plan.changes.map((id) => {
                  const old = event.sessions.find((s) => s.id === id)!;
                  const now = plan.sessions.find((s) => s.id === id)!;
                  return (
                    <span key={id}>
                      {old.name}{" "}
                      <b>
                        {old.room} {time(old.start)}
                      </b>{" "}
                      <ArrowRight />{" "}
                      <b>
                        {now.room} {time(now.start)}
                      </b>
                    </span>
                  );
                })}
              </div>
            )}
            <div className="legend">
              <span>
                <i />
                Scheduled
              </span>
              <span>
                <i />
                Moved
              </span>
              <span>
                <i />
                Closed
              </span>
              <span>
                <LockKeyhole />
                Pinned
              </span>
            </div>
          </section>
          <aside className={styles.decision} id="workbench-decision" tabIndex={-1}>
            <div className="railhead">
              {ready
                ? "Decision"
                : shown.checks.length
                  ? "Publication"
                  : "Planning rules"}
            </div>
            <h2>
              <Waypoints />{" "}
              {shown.checks.length
                ? "Internal verification"
                : ready
                  ? "Repair options"
                  : "Event constraints"}
            </h2>
            {ready ? (
              <div className="choices">
                <p className="why">
                  {plan.changes.length > 1
                    ? `${plan.changes.length} linked sessions move to keep room, time and resource constraints clear.`
                    : target
                      ? `${target.name} is the affected session. Review its new room, time and shared-resource connections before approval.`
                      : "Review the returned schedule and its constraint evidence."}
                </p>
                {plans.map((p) => {
                  const changed = p.sessions.filter((session) =>
                    p.changes.includes(session.id),
                  );
                  const primary = changed[0] ?? p.sessions[0];
                  const other =
                    changed[1] ??
                    p.sessions.find((session) => session.id !== primary.id);
                  return (
                    <button
                      key={p.id}
                      aria-pressed={p.id === plan.id}
                      onClick={() => {
                        pick(p.id);
                        setProposalView("proposed");
                        hold(false);
                      }}
                    >
                      <strong>
                        {rooms[primary.room] ?? primary.room} ·{" "}
                        {time(primary.start)}
                        {p.id === plan.id && <Check />}
                      </strong>
                      <span>
                        {p.changes.length}{" "}
                        {p.changes.length === 1 ? "move" : "moves"} ·{" "}
                        {p.score[1]} seats · {p.score[2]} min · ₹
                        {p.score[3] / 100}{" "}
                      </span>
                      {p.id === plan.id ? (
                        <small className="choice-selection">
                          {p.id === shown.recommended
                            ? `Selected · ${shown.mode === "live" ? "AI recommended" : "best fit"}`
                            : "Selected · alternative"}
                        </small>
                      ) : p.id === shown.recommended ? (
                        <small className="choice-selection">
                          {shown.mode === "live" ? "AI recommended" : "Best fit"}
                        </small>
                      ) : null}
                      <small>
                        {other ? (
                          <>
                            {other.name}
                            {p.changes.includes(other.id)
                              ? " → "
                              : " stays in "}
                            {rooms[other.room] ?? other.room} ·{" "}
                            {time(other.start)}
                          </>
                        ) : (
                          `${primary.people} people · ${primary.need ?? "no equipment constraint"}`
                        )}
                      </small>
                    </button>
                  );
                })}
                <p className="metric-note">
                  Seats count each changed session. Minutes sum absolute shifts.
                  Room costs include all bookings. Capacity, equipment and end
                  times checked.
                </p>
                {plans.length < 3 && (
                  <small>
                    Only {plans.length} distinct target placement
                    {plans.length === 1 ? "" : "s"} passed. See constraint
                    details below.
                  </small>
                )}
                {plans[1] &&
                  plans[0].score.every((v, i) => v === plans[1].score[i]) && (
                    <small>Equal scores use room and time order.</small>
                  )}
                {shown.mode === "live" && <p>{shown.agent?.reason}</p>}
              </div>
            ) : shown.checks.length ? (
              <>
                <div className="checks">
                  <p>External attendee access requires a separate browser check.</p>
                  {shown.checks.map((c) => (
                    <p key={c.name}>
                      {c.ok ? <CircleCheck /> : <TriangleAlert />}
                      {c.name} <small>{c.scope === "in_process_http" || ["attendee page", "calendar download"].includes(c.name) ? "In-process HTTP" : "Database"}</small>
                      <span>{c.ok ? "Passed" : "Failed"}</span>
                    </p>
                  ))}
                </div>
                <small>
                  {new Date(shown.checks[0].at).toLocaleTimeString("en-GB", {
                    timeZone: "Asia/Kolkata",
                  })}{" "}
                  IST · Sandbox only
                </small>
              </>
            ) : (
              <div className="facts">
                {[
                  [
                    <Users key="u" />,
                    primarySession?.name ?? "Scheduled session",
                    `${primarySession?.people ?? 0} people · ${primarySession?.need ?? "no equipment"}${primarySession?.until ? ` · latest ${time(primarySession.until)}` : ""}`,
                  ],
                  [
                    <Clock3 key="t" />,
                    linkedResource
                      ? `Shared resource · ${linkedResource.resource}`
                      : "Location readiness",
                    linkedResource
                      ? `${linkedResource.name} shares this resource with linked sessions`
                      : lateOpening
                        ? `${lateOpening.name} opens at ${time(lateOpening.opens)}`
                        : `Event buffer ${event.buffer} minutes`,
                  ],
                  [
                    <MapPin key="m" />,
                    "Event budget",
                    `₹${(event.budget / 100).toLocaleString("en-IN")} · ${event.rooms.length} rooms`,
                  ],
                  [
                    <LockKeyhole key="l" />,
                    pinnedSession
                      ? `${pinnedSession.name} stays fixed`
                      : "No pinned session",
                    pinnedSession
                      ? `${time(pinnedSession.start)} · ${rooms[pinnedSession.room] ?? pinnedSession.room}`
                      : "All sessions can be considered for repair",
                  ],
                ].map(([icon, title, detail]) => (
                  <div key={String(title)}>
                    {icon}
                    <div>
                      <strong>{title}</strong>
                      <small>{detail}</small>
                    </div>
                  </div>
                ))}
              </div>
            )}
            {status === "failed" &&
              shown.checks.some(
                (c) => c.name.includes("calendar") && !c.ok,
              ) && (
                <button
                  onClick={() =>
                    send("repair-calendar", { digest: plan.digest })
                  }
                >
                  Reissue approved calendar
                </button>
              )}
            {blocked && (
              <div className="refusal">
                {status === "infeasible" ? "No valid schedule. " : ""}{" "}
                {shown.reasons.at(-1)}
              </div>
            )}
            {redirected && (
              <div className="receipt">
                <Check /> Redirect saved · 1 volunteer
              </div>
            )}
            {!!receipts.length && (
              <section
                className="receipt-panel"
                aria-labelledby="receipt-heading"
              >
                <h3 id="receipt-heading">Recovery receipts</h3>
                <p>Recorded effects from this run</p>
                <div className="receipts">
                  {receipts.map((receipt, index) => (
                    <div key={`${receipt.key}-${index}`}>
                      <Check />
                      <b>{receipt.key}</b>
                      <span>{receipt.detail}</span>
                    </div>
                  ))}
                </div>
              </section>
            )}
            {ready && !simulation && redirectNeeded && !redirected && (
              <label className="pause">
                <input
                  type="checkbox"
                  checked={pause}
                  onChange={(e) => hold(e.target.checked)}
                />{" "}
                Pause after volunteer redirect
              </label>
            )}
            {(ready || state.published) && (
              <section className={`confirm ${styles.nextAction}`}>
                <div>
                  <strong>
                    {simulation
                      ? "Preview only"
                      : verified
                        ? "Schedule published"
                        : status === "failed"
                          ? "Check the failed records"
                          : "Approval scope"}
                  </strong>
                  <p>
                    {simulation
                      ? "Apply these closures to generate a proposal for approval."
                      : state.published
                        ? "Notifications queued in the sandbox. No messages sent."
                        : (redirected
                            ? "Keep redirect"
                            : redirectNeeded
                              ? "Assign volunteer"
                              : "Update room assignments") +
                          " · " +
                          (pause
                            ? "Pause before reservation"
                            : "Reserve rooms · Publish schedule and calendar · Queue notices")}
                  </p>
                </div>
                {action}
              </section>
            )}
          </aside>
        </div>

        {!!shown.witnesses?.length && (
          <details className="witnesses">
            <summary>Feasibility witnesses · {shown.witnesses.length}</summary>
            {shown.witnesses.map((witness, index) => (
              <article key={`${index}-${witness.reason}`}>
                <strong>{witness.reason}</strong>
                <p>
                  Closures:{" "}
                  {witness.closures
                    .map(
                      (closure) =>
                        `${rooms[closure.room] ?? closure.room} ${time(closure.start)}–${time(closure.end)}`,
                    )
                    .join(" · ") || "none"}
                </p>
                {witness.plan && (
                  <small>
                    {witness.plan.sessions
                      .map(
                        (s) =>
                          s.name + " → " + rooms[s.room] + " " + time(s.start),
                      )
                      .join(" · ")}
                  </small>
                )}
              </article>
            ))}
          </details>
        )}
        {shown.mode === "live" && shown.agent && (
          <section className={`agent-notes ${styles.agent}`}>
            <div className="railhead">LIVE NVIDIA INVESTIGATION</div>
            {configuredModel && (
              <p className="provider-model">Configured model: {configuredModel}</p>
            )}
            <h2>{shown.agent.incident || "Incident evidence"}</h2>
            {shown.agent.next_action && (
              <p>
                <b>Next action:</b> {shown.agent.next_action}
              </p>
            )}
            {shown.agent.reason && (
              <p>
                <b>Reason:</b> {shown.agent.reason}
              </p>
            )}
            {shown.agent.budget?.requests !== undefined && (
              <p>
                <b>Investigation budget:</b> {shown.agent.budget.requests} /{" "}
                {shown.agent.budget.request_limit}
              </p>
            )}
            {shown.agent.budget?.model_turns !== undefined && (
              <p>
                <b>Model turns:</b> {shown.agent.budget.model_turns}
              </p>
            )}
            {!!shown.agent.observations?.length && (
              <ol aria-label="Actual investigation tool observations">
                {shown.agent.observations.map((observation) => (
                  <li key={observation.id}>
                    <b>{observation.tool}</b>
                    <span>
                      {observation.summary}
                      {!!observation.plans?.length && (
                        <span className="observed-plans">
                          {" "}
                          Observed plan IDs: {observation.plans
                            .map((plan) => plan.id)
                            .join(", ")}
                        </span>
                      )}
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </section>
        )}
        {!!shown.graph?.length && (
          <details id="connections" className={`impact ${styles.evidence}`}>
            <summary>
              Why affected?{" "}
              {focusId && sessionName(focusId)
                ? " · " + sessionName(focusId)
                : ""}
            </summary>
            {focusId && (
              <button onClick={() => setFocusId("")}>
                Show all dependencies
              </button>
            )}
            <ol className="impact-edges">
              {shown.graph
                .filter(
                  (e) =>
                    !focusId || e.source === focusId || e.target === focusId,
                )
                .filter(
                  (e) =>
                    !plans.some(
                      (p) =>
                        e.label.startsWith(p.id + " ") ||
                        e.label.startsWith(p.id + ":"),
                    ) || e.label.startsWith(plan?.id),
                )
                .map((edge, index) => (
                  <li className={`impact-edge kind-${edge.kind}`} key={index}>
                    {[edge.source, edge.target]
                      .map((node, i) => (
                        <span key={i}>
                          {sessionName(node) ? (
                            <button
                              className="impact-node"
                              onClick={() => focusGraphNode(node)}
                            >
                              {sessionName(node)}
                            </button>
                          ) : (
                            node
                          )}
                        </span>
                      ))
                      .flatMap((node, i) =>
                        i
                          ? [
                              <span key="arrow" className="impact-link">
                                →
                              </span>,
                              node,
                            ]
                          : [node],
                      )}
                    <span className="impact-fact">
                      <b>{edge.kind}</b>
                      {edge.label.replace(plan?.id, "This plan")}
                    </span>
                  </li>
                ))}
            </ol>
          </details>
        )}
        <section className={`journal ${styles.timeline}`} aria-labelledby="journal-heading">
          <div className="journal-title">
            <h2 id="journal-heading">Execution timeline</h2>
            <span className={`journal-state ${journalStatus}`}>
              {journalStatus === "connected"
                ? "CONNECTED"
                : journalStatus === "connecting"
                  ? "CONNECTING"
                  : `RECONNECTING · ${journalRetries}`}
            </span>
          </div>
          {journal.length ? (
            <ol>
              {journal
                .slice(-12)
                .reverse()
                .map((entry) => {
                  const key = `${entry.source ?? ""}:${entry.action ?? ""}`.toLowerCase();
                  const title =
                    key.includes("create")
                      ? "Workspace initialized"
                      : key.includes("incident")
                        ? "Incident evaluated"
                        : key.includes("fault")
                          ? "Second disruption recorded"
                          : key.includes("approve")
                            ? entry.detail.toLowerCase().includes("paused")
                              ? "Approval paused after redirect"
                              : "Recovery approved"
                            : key.includes("verify")
                              ? "Schedule verified"
                              : key.includes("reset")
                                ? "Run reset"
                                : key.includes("import")
                                  ? "Event imported"
                                  : entry.detail;
                  return (
                    <li key={entry.seq}>
                      <span className="journal-dot" />
                      <time>
                        {entry.at
                          ? new Date(entry.at).toLocaleTimeString("en-GB", {
                              timeZone: event.zone || "Asia/Kolkata",
                            })
                          : `#${entry.seq}`}
                      </time>
                      <b>{title}</b>
                      <span>
                        {entry.detail !== title ? entry.detail : null}
                        <details className={styles.techEvidence}>
                          <summary>Technical evidence</summary>
                          <code>
                            {entry.source} · {entry.action} · {entry.status} · rev{" "}
                            {entry.revision}
                            {entry.reason ? ` · ${entry.reason}` : ""}
                          </code>
                        </details>
                      </span>
                    </li>
                  );
                })}
            </ol>
          ) : (
            <p>No recovery events recorded yet.</p>
          )}
        </section>
        <div className="tools">
          <details className="closure-file">
            <summary>Closure CSV</summary>
            <p>
              Replace all current closures with the uploaded list. The file uses
              room IDs from this event and 24-hour times in IST.
            </p>
            <a href="/api/v1/template.csv">Download Harbour template</a>
            <label className="upload">
              <Upload /> Import CSV
              <input
                type="file"
                aria-label="Replace closures from CSV"
                accept=".csv,text/csv"
                disabled={busy}
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (!file) return;
                  if (file.size > 4096) {
                    setMessage("Choose a CSV under 4 KiB.");
                    return;
                  }
                  if (
                    window.confirm(
                      "Replace all current closures and recalculate? This invalidates the current approval.",
                    )
                  )
                    await send("incidents", {
                      csv: await file.text(),
                      objective,
                    });
                }}
              />
            </label>
          </details>
          <details>
            <summary>Constraint details</summary>
            {shown.paths.map((p) => (
              <p key={p.join()}>
                {p
                  .map((x, i) =>
                    i === 0
                      ? rooms[x]
                      : event.sessions.find((s) => s.id === x)?.name || x,
                  )
                  .join(" → ")}
              </p>
            ))}
            {[
              ...shown.trace,
              ...shown.reasons,
              ...receipts.map((r) => r.detail),
            ].map((t, i) => (
              <p key={i}>{t}</p>
            ))}
            {!shown.trace.length && (
              <p>Find repairs to trace the room conflict.</p>
            )}
          </details>
          <details className="event-editor">
            <summary>Event editor · preview and confirm</summary>
            <p>
              Edit a single day in IST. Use up to 8 rooms, 12 sessions, 6
              movable sessions and 8 start times. Confirming opens a new event
              with its own attendee link.
            </p>
            <div className="example-controls">
              <button onClick={() => loadExample("harbour")}>
                Load Harbour example
              </button>
              <button onClick={() => loadExample("tidal")}>
                Load Tidal example
              </button>
              <button
                onClick={() => {
                  setImportPreview(null);
                  setEditorText(JSON.stringify(state.event, null, 2));
                }}
              >
                Discard edits
              </button>
            </div>
            <a
              className="export-event"
              href={`/api/v1/runs/${encodeURIComponent(state.id)}/export`}
            >
              Export original event JSON
            </a>
            {typeof draft.name === "string" && (
              <div className="metadata-editor">
                <label>
                  Event name
                  <input
                    value={draft.name}
                    onChange={(e) => updateDraft({ name: e.target.value })}
                  />
                </label>
                <label>
                  City
                  <input
                    value={typeof draft.city === "string" ? draft.city : ""}
                    onChange={(e) => updateDraft({ city: e.target.value })}
                  />
                </label>
                <label>
                  Event date
                  <input
                    type="date"
                    value={typeof draft.date === "string" ? draft.date : ""}
                    onChange={(e) => updateDraft({ date: e.target.value })}
                  />
                </label>
                <label>
                  Room budget in paise
                  <input
                    min={0}
                    type="number"
                    value={typeof draft.budget === "number" ? draft.budget : 0}
                    onChange={(e) =>
                      updateDraft({ budget: Number(e.target.value) })
                    }
                  />
                </label>
                {Array.isArray(draft.rooms) &&
                  draft.rooms.slice(0, 8).map((r, i) =>
                    r && typeof r.name === "string" ? (
                      <label key={i}>
                        {r.name} seats
                        <input
                          type="number"
                          min={1}
                          value={
                            typeof r.capacity === "number" ? r.capacity : 0
                          }
                          onChange={(e) =>
                            updateDraft({
                              rooms: draft.rooms?.map((v, j) =>
                                i === j
                                  ? { ...v, capacity: Number(e.target.value) }
                                  : v,
                              ),
                            })
                          }
                        />
                      </label>
                    ) : null,
                  )}
              </div>
            )}
            <label htmlFor="event-json">EVENT JSON</label>
            <textarea
              id="event-json"
              spellCheck={false}
              value={editorText}
              onChange={(e) => {
                setEditorText(e.target.value);
                setImportPreview(null);
              }}
            />
            <button onClick={previewEvent} disabled={busy}>
              Preview JSON
            </button>
            <div className="csv-import">
              <h3>Room CSV</h3>
              <a href="/api/v1/templates/rooms.csv">Download room template</a>
              <textarea
                aria-label="Rooms CSV"
                value={roomsCsv}
                onChange={(e) => {
                  setImportPreview(null);
                  setRoomsCsv(e.target.value);
                }}
                placeholder="Paste room rows or choose a file"
              />
              <label className="upload">
                <Upload /> Choose rooms CSV
                <input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={async (e) => {
                    setImportPreview(null);
                    const file = e.target.files?.[0];
                    if (file && file.size <= 16384)
                      setRoomsCsv(await file.text());
                    else setImportMessage("Choose a rooms CSV under 16 KiB.");
                  }}
                />
              </label>
            </div>
            <div className="csv-import">
              <h3>Session CSV</h3>
              <a href="/api/v1/templates/sessions.csv">
                Download session template
              </a>
              <textarea
                aria-label="Sessions CSV"
                value={sessionsCsv}
                onChange={(e) => {
                  setImportPreview(null);
                  setSessionsCsv(e.target.value);
                }}
                placeholder="Paste session rows or choose a file"
              />
              <label className="upload">
                <Upload /> Choose sessions CSV
                <input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={async (e) => {
                    setImportPreview(null);
                    const file = e.target.files?.[0];
                    if (file && file.size <= 16384)
                      setSessionsCsv(await file.text());
                    else
                      setImportMessage("Choose a sessions CSV under 16 KiB.");
                  }}
                />
              </label>
            </div>
            <button
              onClick={previewCsv}
              disabled={busy || !roomsCsv || !sessionsCsv}
            >
              Preview both CSV files
            </button>
            {importMessage && (
              <p className="import-message" role="status">
                {importMessage}
              </p>
            )}
            {importPreview && (
              <div className="import-review">
                <strong>
                  Validated event · {importPreview.event.name} ·{" "}
                  {importPreview.event.rooms.length} rooms ·{" "}
                  {importPreview.event.sessions.length} sessions
                </strong>
                <pre>{JSON.stringify(importPreview.event, null, 2)}</pre>
                <button
                  className="primary"
                  onClick={confirmImport}
                  disabled={busy}
                >
                  Confirm and create new run
                </button>
              </div>
            )}
          </details>
          <button
            disabled={busy || !event.rooms.some((r) => r.av)}
            onClick={() =>
              send("incidents", {
                closures: event.rooms
                  .filter((r) => r.av)
                  .map(({ id }) => ({
                    room: id,
                    start: Math.min(...event.sessions.map((s) => s.start)),
                    end: Math.max(
                      ...event.sessions.map((s) => s.start + s.duration),
                    ),
                  })),
              })
            }
          >
            Close all AV rooms
          </button>
        </div>
        {!ready && !paused && !shown.published && (
          <div className="mobileAction">{action}</div>
        )}
      </div>
    </main>
  );
}
