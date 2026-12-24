import { nodesByType } from "./graph";

const byNumber = new Map(nodesByType("papers").filter((p) => p.data.arxiv).map((p) => [String(p.data.arxiv), p]));

/** In escaped text, "arXiv 2502.14753" becomes a link: to the atlas page, by name, when the paper is here. */
export const citeLinks = (html: string) => html.replace(/arXiv[: ]?\s?(\d{4}\.\d{4,5})/g, (m, n) => {
  const p = byNumber.get(n);
  return p ? `<a href="/papers/${p.id}">${String(p.data.short ?? p.label).replace(/&/g, "&amp;").replace(/</g, "&lt;")}</a>` : `<a href="https://arxiv.org/abs/${n}">${m}</a>`;
}).replace(/\((https:\/\/([^\s\/)]+)[^\s)]*)\)/g, '(<a href="$1">$2</a>)');
export const cite = (t: unknown) => citeLinks(String(t ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;"));
