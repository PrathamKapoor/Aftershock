export const duration = 18_000;

export const stages = [
  { start: 0, title: "Schedule on track", tone: "stable" },
  { start: 3, title: "Auditorium A closes", tone: "warning" },
  { start: 5, title: "Trace the impact", tone: "warning" },
  { start: 8, title: "Hall D selected", tone: "repair" },
  { start: 10, title: "The backup closes", tone: "warning" },
  { start: 12, title: "Preserve the redirect. Replan.", tone: "repair" },
  { start: 15, title: "Updated schedule published", tone: "stable" },
] as const;

export const plot = { width: 720, height: 320 };

const leftGutter = 136;
const rightEdge = 696;
const colW = (rightEdge - leftGutter) / 4;
const timeX = [
  leftGutter,
  leftGutter + colW,
  leftGutter + colW * 2,
  leftGutter + colW * 3,
  rightEdge,
];
const rowTop = 50;
const rowH = 44;
const roomY = [
  rowTop + rowH * 0.5,
  rowTop + rowH * 1.5,
  rowTop + rowH * 2.5,
  rowTop + rowH * 3.5,
  rowTop + rowH * 4.5,
];
const roomNames = [
  "Auditorium A",
  "Studio B",
  "Seminar C",
  "Hall D",
  "Courtyard",
];

const colors = {
  ink: "#e6edf7",
  room: "#cbd5e1",
  dim: "#7c8ea6",
  grid: "rgba(148, 163, 184, 0.13)",
  axis: "rgba(148, 163, 184, 0.22)",
  blue: "#7aa2f7",
  mint: "#5fd3b3",
  amber: "#e5a663",
};

const sans = '"Inter", "Segoe UI", system-ui, sans-serif';

type Point = readonly [number, number];

function curve(t: number, start: number, end: number) {
  const u = Math.max(0, Math.min(1, (t - start) / (end - start)));
  return u * u * (3 - 2 * u);
}

function rounded(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  width: number,
  height: number,
  radius: number,
  fill: string,
  stroke?: string,
) {
  ctx.beginPath();
  ctx.roundRect(x, y, width, height, radius);
  ctx.fillStyle = fill;
  ctx.fill();
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 1;
    ctx.stroke();
  }
}

function text(
  ctx: CanvasRenderingContext2D,
  value: string,
  x: number,
  y: number,
  color: string,
  font: string,
) {
  ctx.font = font;
  ctx.fillStyle = color;
  ctx.textBaseline = "middle";
  ctx.fillText(value, x, y);
}

function route(
  ctx: CanvasRenderingContext2D,
  from: Point,
  to: Point,
  progress: number,
  color: string,
  dashed = false,
) {
  if (progress <= 0.01) return;
  const [x0, y0] = from;
  const [x1, y1] = to;
  const bend = Math.max(x0, x1) + 52;
  const pts: Point[] = [];
  for (let i = 0; i <= 36; i++) {
    const t = (progress * i) / 36;
    const u = 1 - t;
    pts.push([
      u ** 3 * x0 + 3 * t * u * bend + t ** 3 * x1,
      u ** 3 * y0 + 3 * t * u * u * y0 + 3 * u * t * t * y1 + t ** 3 * y1,
    ]);
  }
  ctx.save();
  ctx.lineWidth = 1.25;
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  if (dashed) ctx.setLineDash([3, 4]);
  ctx.beginPath();
  ctx.moveTo(...pts[0]);
  for (const pt of pts.slice(1)) ctx.lineTo(...pt);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.beginPath();
  ctx.arc(...pts[36], 2.5, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function block(
  ctx: CanvasRenderingContext2D,
  name: string,
  column: number,
  row: number,
  style: "normal" | "muted" | "repair" | "pinned",
  opacity = 1,
) {
  if (opacity <= 0.01) return;
  const x = timeX[column] + 4;
  const y = roomY[row] - 14;
  const w = colW - 8;
  const palette = {
    normal: ["rgba(59, 102, 196, 0.22)", "rgba(122, 162, 247, 0.45)", "#e2ebfb", "#7aa2f7"],
    muted: ["rgba(100, 116, 139, 0.14)", "rgba(148, 163, 184, 0.25)", "#94a3b8", "#64748b"],
    repair: ["rgba(59, 102, 196, 0.34)", "rgba(130, 170, 255, 0.65)", "#f4f7ff", "#93b8ff"],
    pinned: ["rgba(15, 118, 110, 0.22)", "rgba(95, 211, 179, 0.36)", "#d2f3ea", "#5fd3b3"],
  };
  const [fill, stroke, ink, bar] = palette[style];
  ctx.save();
  ctx.globalAlpha = opacity;
  rounded(ctx, x, y, w, 28, 5, fill, stroke);
  ctx.fillStyle = bar;
  ctx.fillRect(x + 7, y + 8, 2, 12);
  text(ctx, name, x + 14, y + 14.5, ink, `500 11.5px ${sans}`);
  ctx.restore();
}

function closure(
  ctx: CanvasRenderingContext2D,
  row: number,
  column: number,
  span: number,
  opacity: number,
) {
  if (opacity <= 0.01) return;
  const x = timeX[column] + 2;
  const y = roomY[row] - 17;
  const w = colW * span - 4;
  const h = 34;
  ctx.save();
  ctx.globalAlpha = opacity;
  rounded(ctx, x, y, w, h, 4, "rgba(180, 83, 9, 0.10)", "rgba(229, 166, 99, 0.28)");
  ctx.clip();
  ctx.strokeStyle = "rgba(229, 166, 99, 0.14)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let i = -h; i < w + h; i += 10) {
    ctx.moveTo(x + i, y + h);
    ctx.lineTo(x + i + h, y);
  }
  ctx.stroke();
  const labelText = "Closed";
  ctx.font = `500 10px ${sans}`;
  const tw = ctx.measureText(labelText).width;
  text(ctx, labelText, x + w - tw - 8, y + 11, colors.amber, `500 10px ${sans}`);
  ctx.restore();
}

export function drawRecovery(ctx: CanvasRenderingContext2D, elapsed: number) {
  const t = elapsed / 1000;
  const firstClose = curve(t, 3, 4);
  const firstRepair = curve(t, 8, 8.85);
  const secondClose = curve(t, 10, 11.1);
  const reroute = curve(t, 12, 14.5);
  const final = curve(t, 15, 16);

  ctx.clearRect(0, 0, plot.width, plot.height);

  // Subtle horizontal & vertical scheduling grid
  ctx.strokeStyle = colors.grid;
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let row = 0; row <= roomY.length; row++) {
    const y = Math.round(rowTop + row * rowH) + 0.5;
    ctx.moveTo(20, y);
    ctx.lineTo(rightEdge, y);
  }
  for (let col = 0; col < timeX.length; col++) {
    const x = Math.round(timeX[col]) + 0.5;
    ctx.moveTo(x, rowTop - 8);
    ctx.lineTo(x, rowTop + roomY.length * rowH);
    const labelStr = `${10 + col}:00`;
    ctx.font = `400 10.5px ${sans}`;
    const lw = ctx.measureText(labelStr).width;
    text(ctx, labelStr, x - lw / 2, rowTop - 20, colors.dim, `400 10.5px ${sans}`);
  }
  ctx.stroke();

  // Quiet room labels
  for (let row = 0; row < roomY.length; row++) {
    text(ctx, roomNames[row], 22, roomY[row], colors.room, `450 11.5px ${sans}`);
  }

  // Unavailable windows
  closure(ctx, 0, 0, 4, firstClose);
  closure(ctx, 1, 1, 1, secondClose);
  closure(ctx, 3, 1, 1, secondClose);

  // Subtle transition connectors
  ctx.save();
  ctx.globalAlpha = (1 - 0.82 * firstRepair) * (1 - reroute);
  route(ctx, [timeX[1] - 4, roomY[0]], [timeX[1] + 4, roomY[3]], curve(t, 5, 7.8), colors.blue, true);
  route(ctx, [timeX[1] - 4, roomY[0]], [timeX[1] + 4, roomY[1]], curve(t, 5.25, 7), "rgba(122, 162, 247, 0.55)", true);
  ctx.restore();

  ctx.save();
  ctx.globalAlpha = 1 - 0.55 * final;
  route(ctx, [timeX[1] + 6, roomY[3]], [timeX[1] - 4, roomY[1]], reroute, colors.blue);
  route(ctx, [timeX[1] - 4, roomY[1]], [timeX[1] - 4, roomY[2]], curve(t, 12.55, 14.7), colors.mint);
  ctx.restore();

  // Session blocks
  block(ctx, "Keynote", 0, 0, firstClose ? "muted" : "normal", 1 - firstRepair);
  block(ctx, "Keynote", 1, 3, secondClose ? "muted" : "repair", firstRepair * (1 - reroute));
  block(ctx, "Keynote", 0, 1, "repair", reroute);
  block(ctx, "Workshop", 0, 1, "normal", 1 - reroute);
  block(ctx, "Workshop", 0, 2, "repair", curve(t, 13, 14.7));
  block(ctx, "Lunch", 3, 4, "pinned");

  // Clean integrated single-line status annotation (no nested rounded box!)
  const hasRedirect = t >= 8.7;
  const lineY = rowTop + roomY.length * rowH + 24;
  ctx.strokeStyle = colors.grid;
  ctx.beginPath();
  ctx.moveTo(20, rowTop + roomY.length * rowH + 0.5);
  ctx.lineTo(rightEdge, rowTop + roomY.length * rowH + 0.5);
  ctx.stroke();

  ctx.fillStyle = hasRedirect ? colors.mint : colors.dim;
  ctx.beginPath();
  ctx.arc(26, lineY, 2.5, 0, Math.PI * 2);
  ctx.fill();

  text(
    ctx,
    hasRedirect ? "Volunteer held at Auditorium A" : "Volunteer standby",
    36,
    lineY,
    colors.ink,
    `450 11.5px ${sans}`,
  );
  const receipt = hasRedirect ? "1 redirect recorded" : "No redirect yet";
  ctx.font = `400 11px ${sans}`;
  text(
    ctx,
    receipt,
    rightEdge - ctx.measureText(receipt).width,
    lineY,
    hasRedirect ? colors.mint : colors.dim,
    `400 11px ${sans}`,
  );
}
