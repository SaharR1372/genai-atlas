// RSS feed of papers newly added to the atlas, newest first, by the day each entry was verified
// (status.added_on). Built with the site, so it updates with every deploy.
import type { APIRoute } from "astro";
import { nodesByType } from "../lib/graph";
import { fullTitle } from "../lib/text";

const added = (p: any) => p.data.status?.added_on ?? p.data.status?.verified_on;
const esc = (s: string) =>
  String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export const GET: APIRoute = ({ site }) => {
  const base = `${(site?.toString() ?? "").replace(/\/$/, "")}${import.meta.env.BASE_URL.replace(/\/$/, "")}`;
  const papers = nodesByType("papers")
    .filter((p) => p.data.status?.added_on ?? p.data.status?.verified_on)
    .sort((a, b) => String(added(b)).localeCompare(String(added(a))) ||
      String(b.date ?? "").localeCompare(String(a.date ?? "")))
    .slice(0, 40);
  const items = papers.map((p) => {
    const url = `${base}/papers/${p.id}/`;
    const pub = new Date(`${added(p)}T12:00:00Z`).toUTCString();
    const year = String(p.date ?? "").slice(0, 4);
    return `    <item>
      <title>${esc(`${fullTitle(p.data.short, p.data.title ?? p.label)} (${year})`)}</title>
      <link>${url}</link>
      <guid isPermaLink="true">${url}</guid>
      <pubDate>${pub}</pubDate>
      <category>${esc(p.tier ?? "")}</category>
      <description>${esc(String(p.data.summary ?? "").trim())}</description>
    </item>`;
  });
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Generative Vision Atlas: new papers</title>
    <link>${base}/</link>
    <atom:link href="${base}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>Papers added to the Generative Vision Atlas, each checked against its source and placed in its research lines.</description>
    <language>en</language>
${items.join("\n")}
  </channel>
</rss>
`;
  return new Response(xml, { headers: { "Content-Type": "application/rss+xml; charset=utf-8" } });
};
