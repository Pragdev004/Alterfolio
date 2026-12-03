import type { CardOut } from "./api/types";

const W = 1200;
const PAD = 64;
const INK = "#1b1f23";
const MUTED = "#5b636b";
const PAPER = "#fbfaf7";
const RULE = "#d9d5cb";

/** Greedy word wrap with the canvas's own metrics. Draws the server's strings as given: nothing here formats a number. */
function wrap(ctx: CanvasRenderingContext2D, text: string, width: number): string[] {
  const out: string[] = [];
  let line = "";
  for (const word of text.split(/\s+/)) {
    const next = line ? `${line} ${word}` : word;
    if (line && ctx.measureText(next).width > width) {
      out.push(line);
      line = word;
    } else line = next;
  }
  if (line) out.push(line);
  return out;
}

/** Draw the audit card to a PNG. Pure drawing of server strings; the card carries no PAN, account, symbol or ISIN to begin with. */
export async function renderCardPng(card: CardOut): Promise<Blob> {
  const canvas = document.createElement("canvas");
  canvas.width = W;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("This browser cannot draw the card.");
  const inner = W - PAD * 2;
  // First pass measures the height, second pass draws, so the card is exactly as tall as its content.
  const draw = (paint: boolean): number => {
    let y = PAD;
    const text = (s: string, x: number, size: number, color: string, weight = "400", align: CanvasTextAlign = "left") => {
      ctx.font = `${weight} ${size}px system-ui, sans-serif`;
      ctx.fillStyle = color;
      ctx.textAlign = align;
      if (paint) ctx.fillText(s, x, y);
    };
    ctx.font = "700 40px system-ui, sans-serif";
    y += 40;
    text(card.title, PAD, 40, INK, "700");
    y += 34;
    text(`As of ${card.as_of_display}`, PAD, 22, MUTED);
    y += 30;
    for (const l of card.lines) {
      if (paint) {
        ctx.strokeStyle = RULE;
        ctx.beginPath();
        ctx.moveTo(PAD, y - 18);
        ctx.lineTo(W - PAD, y - 18);
        ctx.stroke();
      }
      y += 12;
      text(l.label, PAD, 24, INK);
      text(l.value, W - PAD, 26, INK, "700", "right");
      if (l.note) {
        ctx.font = "400 19px system-ui, sans-serif";
        for (const part of wrap(ctx, l.note, inner)) {
          y += 26;
          text(part, PAD, 19, MUTED);
        }
      }
      y += 34;
    }
    y += 6;
    text("Read with care", PAD, 22, INK, "700");
    ctx.font = "400 19px system-ui, sans-serif";
    for (const d of card.disclosures) {
      for (const part of wrap(ctx, d, inner)) {
        y += 27;
        text(part, PAD, 19, MUTED);
      }
      y += 6;
    }
    y += 34;
    text(card.footer, PAD, 18, MUTED);
    return y + PAD;
  };
  const height = Math.ceil(draw(false));
  canvas.height = height; // resizing resets the context, so the second pass starts clean
  ctx.fillStyle = PAPER;
  ctx.fillRect(0, 0, W, height);
  draw(true);
  return new Promise((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("The card could not be saved."))), "image/png"));
}

/** Hand the PNG to the browser as a download. Local only: nothing is sent anywhere. */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
