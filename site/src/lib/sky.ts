// Placement rules of the home-page sky map, shared by the build (row heights) and the browser (drawing).

export const axisX = (y: number, maxY: number) =>
  y < 2020 ? 0.1 * Math.max(0, y - 2013) / 7 : 0.1 + 0.9 * (y - 2020) / (maxY - 2020);

export type Sizes = { dot: number; star: number; gap: number; strip: number; pad: number; min: number };
export const WIDE: Sizes = { dot: 3, star: 4.3, gap: 1.6, strip: 15, pad: 4, min: 39 };
export const NARROW: Sizes = { dot: 2.2, star: 3.3, gap: 1.2, strip: 20, pad: 4, min: 32 };

// Papers of one row, oldest first: each takes the free place nearest the row's middle line, so no
// two stars overlap and a new paper never moves an older one sideways.
export function pack(papers: { y: number; k: number }[], width: number, maxY: number, z: Sizes) {
  const step = z.dot * 2 + z.gap, placed: { x: number; dy: number; r: number }[] = [];
  let top = 0, bottom = 0;
  for (const p of papers) {
    const x = axisX(p.y, maxY) * width, r = p.k === 0 ? z.star : z.dot;
    let dy = 0;
    for (let n = 0; n < 200; n++) {
      dy = (n % 2 ? 1 : -1) * Math.ceil(n / 2) * (step / 2);
      if (!placed.some((q) => Math.hypot(q.x - x, q.dy - dy) < q.r + r + z.gap)) break;
    }
    placed.push({ x, dy, r });
    top = Math.min(top, dy - r); bottom = Math.max(bottom, dy + r);
  }
  const h = Math.max(z.min, z.strip + (bottom - top) + z.pad * 2);
  const free = h - z.strip - (bottom - top);
  return { placed, h, mid: z.strip + free / 2 - top };
}
