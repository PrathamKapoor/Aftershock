"use client";

import { Pause, Play, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { drawRecovery, duration, plot, stages } from "./draw-recovery";
import styles from "./landing.module.css";

type Playback = "playing" | "paused" | "still";

export default function RecoveryLoop() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const fillRef = useRef<HTMLSpanElement>(null);
  const actions = useRef<{ toggle: () => void; replay: () => void }>(null);
  const [phase, setPhase] = useState(0);
  const [playback, setPlayback] = useState<Playback>("playing");
  const stage = stages[phase];

  useEffect(() => {
    const canvas = canvasRef.current;
    const fill = fillRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !fill || !ctx) return;

    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    let visible = false;
    let frame = 0;
    let elapsed = 0;
    let repeated = false;
    let previousFrame = 0;
    let lastPaint = 0;
    let previousPhase = 0;
    let mode: Playback = "playing";

    function setMode(next: Playback) {
      if (next === mode) return;
      mode = next;
      setPlayback(next);
    }

    function render() {
      if (!canvas || !ctx || !fill) return;
      drawRecovery(ctx, elapsed);
      if (!canvas.dataset.painted) canvas.dataset.painted = "true";
      if (mode === "still") canvas.style.opacity = "1";
      else {
        const fadeOut = Math.min(1, (duration - elapsed) / 390);
        const fadeIn = repeated ? Math.min(1, elapsed / 390) : 1;
        canvas.style.opacity = `${Math.min(fadeOut, fadeIn)}`;
      }
      fill.style.transform = `scaleX(${elapsed / duration})`;
      const nextPhase = stages.findLastIndex(
        (stage) => elapsed >= stage.start * 1000,
      );
      if (nextPhase !== previousPhase) {
        previousPhase = nextPhase;
        setPhase(nextPhase);
      }
    }

    function stop() {
      cancelAnimationFrame(frame);
      frame = 0;
      previousFrame = 0;
      lastPaint = 0;
    }

    function updateFrame(now: number) {
      frame = 0;
      if (previousFrame) elapsed += Math.min(now - previousFrame, 100);
      previousFrame = now;

      if (elapsed >= duration) {
        elapsed %= duration;
        repeated = true;
      }
      if (now - lastPaint >= 30) {
        lastPaint = now;
        render();
      }
      schedule();
    }

    function schedule() {
      if (mode === "playing" && visible && !document.hidden) {
        if (!frame) frame = requestAnimationFrame(updateFrame);
      } else {
        stop();
      }
    }

    function resize() {
      if (!canvas || !ctx) return;
      const { width, height } = canvas.getBoundingClientRect();
      if (!width || !height) return;
      const ratio = Math.min(window.devicePixelRatio || 1, 1.75);
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
      ctx.setTransform(
        canvas.width / plot.width,
        0,
        0,
        canvas.height / plot.height,
        0,
        0,
      );
      render();
    }

    function motionPreference() {
      repeated = false;
      elapsed = media.matches ? duration : 0;
      setMode(media.matches ? "still" : "playing");
      render();
      schedule();
    }

    function replay() {
      if (media.matches) return;
      stop();
      elapsed = 0;
      repeated = false;
      setMode("playing");
      render();
      schedule();
    }

    actions.current = {
      toggle: () => {
        if (mode !== "still") {
          setMode(mode === "playing" ? "paused" : "playing");
          schedule();
        }
      },
      replay,
    };

    const resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(canvas);
    const intersection = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      schedule();
    });
    intersection.observe(canvas);
    window.addEventListener("resize", resize);
    document.addEventListener("visibilitychange", schedule);
    media.addEventListener("change", motionPreference);
    const setupFrame = requestAnimationFrame(() => {
      resize();
      motionPreference();
    });
    void document.fonts?.ready.then(() => {
      render();
    });

    return () => {
      cancelAnimationFrame(setupFrame);
      stop();
      resizeObserver.disconnect();
      intersection.disconnect();
      window.removeEventListener("resize", resize);
      document.removeEventListener("visibilitychange", schedule);
      media.removeEventListener("change", motionPreference);
      actions.current = null;
    };
  }, []);

  const controlLabel =
    playback === "playing" ? "Pause animation" : "Play animation";

  return (
    <figure className={styles.loop} aria-labelledby="loop-caption">
      <div className={styles.loopTop}>
        <div className={styles.loopTitle}>
          <span className={styles.loopGlyph} aria-hidden="true">
            ⌖
          </span>
          <div>
            <strong>Harbour Summit</strong>
            <span>Synthetic recovery illustration</span>
          </div>
        </div>
        <div className={styles.loopPhase} data-tone={stage.tone}>
          <span aria-hidden="true" />
          {stage.title}
        </div>
      </div>
      <div className={styles.plot}>
        <canvas
          ref={canvasRef}
          width={plot.width}
          height={plot.height}
          aria-hidden="true"
        />
      </div>
      <div className={styles.loopBottom}>
        <div className={styles.loopProgress} aria-hidden="true">
          <span ref={fillRef} className={styles.loopFill} />
          {stages.slice(1).map(({ start }) => (
            <i
              key={start}
              style={{ left: `${(start * 100_000) / duration}%` }}
            />
          ))}
        </div>
        <span className={styles.loopRuntime} aria-hidden="true">
          00:18
        </span>
        {playback !== "still" && (
          <div className={styles.loopControls}>
            <button
              type="button"
              aria-label={controlLabel}
              onClick={() => actions.current?.toggle()}
            >
              {playback === "playing" ? (
                <Pause size={15} />
              ) : (
                <Play size={15} />
              )}
            </button>
            <button
              type="button"
              aria-label="Restart animation"
              onClick={() => actions.current?.replay()}
            >
              <RotateCcw size={15} />
            </button>
          </div>
        )}
      </div>
      <figcaption id="loop-caption" className={styles.srOnly}>
        An illustrative timeline shows Auditorium A closing. The keynote first
        moves to Hall D at eleven. A second closure blocks that plan. The
        volunteer stays at the original door while the keynote moves to Studio B
        and the workshop moves to Seminar C. Lunch stays in the Courtyard.
      </figcaption>
    </figure>
  );
}
