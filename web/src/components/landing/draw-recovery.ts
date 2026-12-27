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

export const plot = { width: 620, height: 402 };

const timeX = [145, 256, 367, 478, 589];
const roomY = [90, 142, 194, 246, 298];
const roomNames = [
  "Auditorium A",
  "Studio B",
  "Seminar C",
  "Hall D",
  "Courtyard",
];

const colors = {
  ink: "#e1ecff",
  dim: "#849ab9",
  grid: "#233a5b",
  blue: "#abc2ff",
  mint: "#9ce8ce",
  amber: "#ffc37d",
};

const mono = 'ui-monospace, "Cascadia Mono", monospace';
const sans = '"Manrope Variable", "Segoe UI", sans-serif';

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
  stroke: string,
) {
  ctx.beginPath();
  ctx.roundRect(x, y, width, height, radius);
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = stroke;
  ctx.stroke();
}

function label(
  ctx: CanvasRenderingContext2D,
  value: string,
  x: number,
  y: number,
  color: string,
  font = `12px ${mono}`,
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
  if (!progress) return;
  const [x0, y0] = from;
  const [x1, y1] = to;
  const bending = Math.max(x0, x1) + 80;
  const points: Point[] = [];
  for (let i = 0; i <= 40; i++) {
    const t = (progress * i) / 40;
    const u = 1 - t;
    points.push([
      u ** 3 * x0 + 3 * t * u * bending + t ** 3 * x1,
      u ** 3 * y0 + 3 * t * u * u * y0 + 3 * u * t * t * y1 + t ** 3 * y1,
    ]);
  }
  ctx.save();
  ctx.lineWidth = 1.75;
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  if (dashed) ctx.setLineDash([5, 6]);
  ctx.beginPath();
  ctx.moveTo(...points[0]);
  for (const point of points.slice(1)) ctx.lineTo(...point);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(...points[40], 3.5, 0, Math.PI * 2);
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
  if (!opacity) return;
  const x = timeX[column] + 3;
  const y = roomY[row] - 17;
  const styles = {
    normal: ["#233d68", "#5273ab", colors.ink],
    muted: ["#212b3d", "#51617d", "#a9b9d1"],
    repair: ["#344e9c", "#829eff", "#f0f4ff"],
    pinned: ["#173a43", "#4c8e91", "#d3f5ed"],
  };
  const [fill, stroke, ink] = styles[style];
  ctx.save();
  ctx.globalAlpha = opacity;
  rounded(ctx, x, y, 103, 34, 6, fill, stroke);
  ctx.fillStyle = stroke;
  ctx.fillRect(x + 8, y + 10, 2, 14);
  label(ctx, name, x + 16, y + 17, ink, `650 13px ${sans}`);
  ctx.restore();
}

function closure(
  ctx: CanvasRenderingContext2D,
  row: number,
  column: number,
  width: number,
  opacity: number,
) {
  if (!opacity) return;
  const x = timeX[column];
  const y = roomY[row] - 22;
  ctx.save();
  ctx.globalAlpha = opacity;
  rounded(ctx, x, y, width, 44, 6, "#372f32", "#905f48");
  ctx.clip();
  ctx.strokeStyle = "#745645";
  ctx.lineWidth = 0.7;
  ctx.beginPath();
  for (let i = -44; i < width; i += 11) {
    ctx.moveTo(x + i, y + 44);
    ctx.lineTo(x + i + 44, y);
  }
  ctx.stroke();
  label(ctx, "CLOSED", x + width - 58, y + 11, colors.amber, `10px ${mono}`);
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

  ctx.strokeStyle = colors.grid;
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let row = 0; row < roomY.length; row++) {
    ctx.moveTo(12, roomY[row] + 26.5);
    ctx.lineTo(608, roomY[row] + 26.5);
    label(ctx, roomNames[row], 18, roomY[row], colors.ink, `650 13px ${sans}`);
  }
  for (let column = 0; column < timeX.length; column++) {
    const x = timeX[column];
    ctx.moveTo(x + 0.5, 60);
    ctx.lineTo(x + 0.5, 325);
    label(ctx, `${10 + column}:00`, x - 14, 49, colors.dim);
  }
  ctx.moveTo(12, 64.5);
  ctx.lineTo(608, 64.5);
  ctx.stroke();

  closure(ctx, 0, 0, 443, firstClose);
  closure(ctx, 1, 1, 111, secondClose);
  closure(ctx, 3, 1, 111, secondClose);

  ctx.save();
  ctx.globalAlpha = (1 - 0.8 * firstRepair) * (1 - reroute);
  route(ctx, [249, 90], [252, 246], curve(t, 5, 7.8), colors.blue, true);
  route(ctx, [249, 90], [253, 142], curve(t, 5.25, 7), "#6486bd", true);
  ctx.restore();
  ctx.save();
  ctx.globalAlpha = 1 - 0.62 * final;
  route(ctx, [260, 246], [251, 142], reroute, colors.blue);
  route(ctx, [251, 142], [251, 194], curve(t, 12.55, 14.7), colors.mint);
  ctx.restore();

  block(ctx, "Keynote", 0, 0, firstClose ? "muted" : "normal", 1 - firstRepair);
  block(
    ctx,
    "Keynote",
    1,
    3,
    secondClose ? "muted" : "repair",
    firstRepair * (1 - reroute),
  );
  block(ctx, "Keynote", 0, 1, "repair", reroute);
  block(ctx, "Workshop", 0, 1, "normal", 1 - reroute);
  block(ctx, "Workshop", 0, 2, "repair", curve(t, 13, 14.7));
  block(ctx, "Lunch", 3, 4, "pinned");

  const hasRedirect = t >= 8.7;
  rounded(ctx, 13, 347, 594, 39, 7, "#111f35", "#2a3d5c");
  ctx.fillStyle = hasRedirect ? colors.mint : colors.dim;
  ctx.beginPath();
  ctx.arc(29, 367, 3.5, 0, Math.PI * 2);
  ctx.fill();
  label(
    ctx,
    hasRedirect ? "Volunteer held at Auditorium A" : "Volunteer standby",
    42,
    367,
    colors.ink,
    `650 13px ${sans}`,
  );
  const receipt = hasRedirect ? "1 redirect recorded" : "No redirect yet";
  ctx.font = `12px ${mono}`;
  label(
    ctx,
    receipt,
    591 - ctx.measureText(receipt).width,
    367,
    hasRedirect ? colors.mint : colors.dim,
  );
}
