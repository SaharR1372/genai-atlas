// Small text helpers shared by the pages.

/** Reader-facing names of the importance levels stored in the data. */
export const TIER_LABEL: Record<string, string> = {
  landmark: "landmark", core: "core", "strong-followup": "strong follow-up", emerging: "early result", watchlist: "watchlist",
};
export const TIER_HELP: Record<string, string> = {
  landmark: "Changed how the field works", core: "Needed to understand its research line",
  "strong-followup": "A solid step on an existing idea", emerging: "New work, not yet widely tested or repeated",
  watchlist: "Being followed",
};
export const STATUS_HELP: Record<string, string> = {
  dominant: "what most current systems use", ascendant: "gaining ground", contested: "strong evidence on both sides, or losing ground but still better in some uses",
  emerging: "new, few papers so far", superseded: "mostly replaced by a later approach",
};

const TEX: Record<string, string> = { alpha: "α", beta: "β", Sigma: "Σ", sigma: "σ", times: "×" };
// Emphasis stars sit at word edges; a star between symbols, as in (1+w)*eps, is a product and stays.
const unstar = (t: string) => t.replace(/(^|[\s(“"-])\*([^*\s](?:[^*]*[^*\s])?)\*(?=[\s.,;:)!?”"-]|$)/g, "$1$2");
/** Plain text from a title or summary: no TeX and no Markdown emphasis. */
export const plain = (t: unknown) => raise(unstar(String(t ?? "")
  .replace(/\\([a-zA-Z]+)\s?/g, (_, w) => TEX[w] ?? "").replace(/[${}]/g, ""))).replace(/\s+/g, " ").trim();
/** A long explanation: formulas and symbols stay exactly as written. */
const SUP: Record<string, string> = { "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", "-": "⁻" };
const raise = (t: string) => t.replace(/\^\{?(-?\d+)\}?/g, (_, n) => [...n].map((c) => SUP[c]).join("")).replace(/DiT\^DH/g, "DiTᴰᴴ");
export const prose = (t: unknown) => raise(unstar(String(t ?? ""))).trim();

const norm = (t: string) => t.toLowerCase().replace(/[^a-z0-9α-ω]+/g, " ").trim();
/** "DiT: Scalable Diffusion Models with Transformers", unless the title already says the name. */
export const fullTitle = (short: unknown, title: unknown) => {
  const s = plain(short), t = plain(title);
  return !s || ` ${norm(t)} `.includes(` ${norm(s)} `) ? t : `${s}: ${t}`;
};

/** A description for previews and search engines: whole sentences or words, at most `max` characters. */
export const brief = (t: unknown, max = 200) => {
  const s = plain(t);
  if (s.length <= max) return s;
  const cut = s.slice(0, max), end = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("? "));
  return end > max * 0.45 ? cut.slice(0, end + 1) : `${cut.slice(0, cut.lastIndexOf(" ")).replace(/[,;:(]+$/, "")}…`;
};

export const TIER_GROUP: Record<string, string> = {
  landmark: "Landmark papers", core: "Core papers", "strong-followup": "Strong follow-ups",
  emerging: "Early results", watchlist: "Watchlist",
};

/** Split a long explanation into short paragraphs at sentence ends. */
export const paragraphs = (t: unknown, target = 420): string[] => {
  // Blank lines in the data are the writer's own paragraphs; only a long one is split further.
  const blocks = String(t ?? "").trim().split(/\n\s*\n/);
  if (blocks.length > 1) return blocks.flatMap((b) => (b.length > target * 1.6 ? paragraphs(b, target) : [b.trim()]));
  const s = blocks[0];
  const parts = s.split(/(?<=[.!?][)"”]?)\s+(?=[A-Z0-9“"(])/);
  const sentences: string[] = [];
  for (const p of parts) {
    const last = sentences[sentences.length - 1];
    // "Fig. 3", "et al. (2024)", "vs. SD3" and initials do not end a sentence.
    if (last && /(?:\b(?:Fig|Figs|Sec|Secs|Tab|Eq|Eqs|App|Ref|al|vs|approx|resp|cf|etc|No|Dr|St)|\be\.g|\bi\.e|\b[A-Z])\.$/.test(last)) sentences[sentences.length - 1] = `${last} ${p}`;
    else sentences.push(p);
  }
  const out: string[] = [];
  for (const x of sentences) {
    const last = out[out.length - 1];
    if (last !== undefined && last.length + x.length <= target) out[out.length - 1] = `${last} ${x}`;
    else out.push(x);
  }
  // A very short last paragraph reads better attached to the one before it.
  if (out.length > 1 && out[out.length - 1].length < 90) out.splice(-2, 2, `${out[out.length - 2]} ${out[out.length - 1]}`);
  return out;
};

const SYMBOL: Record<string, string> = { ...TEX, gamma: "γ", epsilon: "ε", varepsilon: "ε", theta: "θ", phi: "φ", tau: "τ", mu: "μ", lambda: "λ", approx: "≈", leq: "≤", le: "≤", geq: "≥", ge: "≥", sim: "~", pm: "±", to: "→", rightarrow: "→", cdot: "·", ell: "ℓ", infty: "∞", in: "∈", psi: "ψ", eta: "η", varphi: "φ", omega: "ω", pi: "π", delta: "δ", Delta: "Δ", equiv: "≡", langle: "⟨", rangle: "⟩", mid: "|", sum: "Σ" };
/** A quoted sentence that may carry LaTeX: symbols become characters, styling commands disappear. */
export const tex = (t: unknown) => String(t ?? "")
  .replace(/\\frac\{((?:[^{}]|\{[^{}]*\})*)\}\{((?:[^{}]|\{[^{}]*\})*)\}/g, "$1/$2")
  .replace(/\\mkern\s*[\d.]+mu|\\(?:nonscript|mathopen|mathclose|mathop|allowbreak)\b(?:\{\})?/g, "")
  .replace(/\\([%&_#$,])/g, (_, c) => (c === "," ? " " : c)).replace(/\\(?:text|math)?(?:bf|it|rm|cal|bb|sc|tt)\b|\\(?:widehat|hat|tilde|bar|bm|boldsymbol|emph|text)\b/g, "")
  .replace(/\\([a-zA-Z]+)\s?/g, (_, w) => SYMBOL[w] ?? "")
  .replace(/([_^])\{((?:[^{}]|\{[^{}]*\})*)\}/g, (_, k, v) => `${k}\u0001${v}\u0002`).replace(/([_^])([A-Za-z0-9α-ωΑ-Ω*])/g, "$1\u0001$2\u0002")
  .replace(/[{}$]/g, "").replace(/\s+/g, " ").replace(/ ([,;:.)])(?=[\s”"]|$)/g, "$1").trim();
/** Text as safe HTML, with x_t and x^t set as real subscripts and superscripts. Only a single letter or symbol takes one, so names like cross_entropy stay. */
export const mathHtml = (t: string) => String(t ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  // plain-text notation: z*_{t-1}, sigma_max, theta_Neon, dZ_t, 2^(s+1)
  .replace(/([A-Za-zα-ωΑ-Ω]\*?)_\{([^{}]*)\}/g, "$1<sub>$2</sub>").replace(/([A-Za-z0-9])\^\{([^{}]*)\}/g, "$1<sup>$2</sup>")
  .replace(/\b(epsilon|eps|theta|sigma|gamma|alpha|beta|lambda|tau)_(max|min|lo|hi|vit|Neon|r|s|i|t)\b/g, (_, a, b) => `${a === "eps" ? "ε" : SYMBOL[a]}<sub>${b}</sub>`)
  .replace(/\bd([A-Z])_t\b/g, "d$1<sub>t</sub>").replace(/\b([zx])\*_([A-Za-z0-9])\b/g, "$1*<sub>$2</sub>").replace(/ȳ_i/g, "ȳ<sub>i</sub>").replace(/ℓ_2/g, "ℓ<sub>2</sub>")
  .replace(/\b(\d+)\^\(([^()]*)\)/g, "$1<sup>$2</sup>")
  .replace(/_\u0001([^\u0001\u0002]*)\u0002/g, "<sub>$1</sub>").replace(/\^\u0001([^\u0001\u0002]*)\u0002/g, "<sup>$1</sup>")
  .replace(/(^|[^A-Za-z0-9_])([A-Za-zα-ωΑ-Ω])_(\*|[A-Za-z0-9]+(?:,[A-Za-z0-9]+)*)(?![A-Za-z0-9_])/g, "$1$2<sub>$3</sub>")
  .replace(/\b(epsilon|theta|sigma|gamma|alpha|beta)_(theta|phi|[a-z0-9])\b/g, (_, a, b) => `${SYMBOL[a]}<sub>${SYMBOL[b] ?? b}</sub>`).replace(/\)\^(gamma|alpha|beta|[a-z])\b/g, (_, a) => `)<sup>${SYMBOL[a] ?? a}</sup>`)
  .replace(/([A-Za-zα-ωΑ-Ω])\^([A-Za-z*])(?![A-Za-z0-9])/g, "$1<sup>$2</sup>").replace(/[\u0001\u0002]/g, "");

/** "23 Dec 2026" from an ISO date. */
export const day = (d: string) => /^\d{4}-\d{2}-\d{2}$/.test(d)
  ? new Date(`${d}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }) : d;

/** Plain text that may hold [name](/path) links: escaped HTML with real links. */
export const linkHtml = (t: unknown) => String(t ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;")
  .replace(/\[([^\]]+)\]\((\/[^)\s]+)\)/g, '<a href="$2">$1</a>');
/** The same text without the link targets. */
export const unlink = (t: unknown) => String(t ?? "").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1");
