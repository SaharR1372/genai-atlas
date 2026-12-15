// RSS feed of papers newly added to the atlas, newest first, by the day each entry was verified
// (status.verified_on). Built with the site, so it updates with every deploy.
import type { APIRoute } from "astro";
import { nodesByType } from "../lib/graph";

const esc = (s: string) =>
  String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export const GET: APIRoute = ({ site }) => {
  const base = `${(site?.toString() ?? "").replace(/\/$/, "")}${import.meta.env.BASE_URL.replace(/\/$/, "")}`;
  const papers = nodesByType("papers")
    .filter((p) => p.data.status?.verified_on)
    .sort((a, b) => String(b.data.status.verified_on).localeCompare(String(a.data.status.verified_on)) ||
      String(b.date ?? "").localeCompare(String(a.date ?? "")))
    .slice(0, 40);
  const items = papers.map((p) => {
    const url = `${base}/papers/${p.id}/`;
    const added = new Date(`${p.data.status.verified_on}T12:00:00Z`).toUTCString();
    const year = String(p.date ?? "").slice(0, 4);
    return `    <item>
      <title>${esc(`${p.data.short ?? p.label} (${year}): ${p.data.title ?? p.label}`)}</title>
      <link>${url}</link>
      <guid isPermaLink="true">${url}</guid>
      <pubDate>${added}</pubDate>
      <category>${esc(p.tier ?? "")}</category>
      <description>${esc(String(p.data.summary ?? "").trim())}</description>
    </item>`;
  });
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Generative Vision Atlas: new papers</title>
    <link>${base}/</link>
    <description>Papers added to the Generative Vision Atlas, each checked against its source and placed in its research lines.</description>
    <language>en</language>
${items.join("\n")}
  </channel>
</rss>
`;
  return new Response(xml, { headers: { "Content-Type": "application/rss+xml; charset=utf-8" } });
};
