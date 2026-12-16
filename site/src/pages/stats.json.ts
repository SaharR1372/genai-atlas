// Live counts for the README badges (shields.io dynamic JSON badges read this file), so the
// numbers follow the data instead of being typed into the README.
import type { APIRoute } from "astro";
import { nodesByType } from "../lib/graph";

export const GET: APIRoute = () => {
  const papers = nodesByType("papers");
  const added = papers
    .map((p) => String(p.data.status?.added_on ?? p.data.status?.verified_on ?? ""))
    .filter(Boolean)
    .sort();
  const body = {
    papers: papers.length,
    lines: nodesByType("lines").length,
    concepts: nodesByType("concepts").length,
    problems: nodesByType("problems").length,
    last_paper_added: added[added.length - 1] ?? null,
  };
  return new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });
};
