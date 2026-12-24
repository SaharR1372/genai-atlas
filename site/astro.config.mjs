import { readFileSync } from "node:fs";
import { defineConfig } from "astro/config";
import mdx from "@astrojs/mdx";
import sitemap from "@astrojs/sitemap";
import baseHref from "./base-href.mjs";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";

// Published as a GitHub Pages project site, which serves from a sub-path. The
// source keeps writing root-absolute links; `baseHref` prefixes them at build time.
// Override both when moving to a custom domain: set site to the domain and base to "/".
// Last-changed dates for paper pages in the sitemap: the day the entry was last checked.
const graph = JSON.parse(readFileSync(new URL("./src/data/graph.json", import.meta.url), "utf8"));
const checked = new Map(graph.nodes.filter((n) => n.nodeType === "papers").map((n) => [n.id, n.data.status?.verified_on]));
const serialize = (item) => {
  const day = checked.get(item.url.match(/\/papers\/([^/]+)\/?$/)?.[1]);
  return day ? { ...item, lastmod: new Date(day).toISOString() } : item;
};

export default defineConfig({
  site: process.env.SITE_URL ?? "https://saharr1372.github.io",
  base: process.env.SITE_BASE ?? "/genai-atlas",
  trailingSlash: "ignore",
  // Concept explanations carry equations ($...$ inline, $$...$$ display), rendered to HTML at build time.
  markdown: { remarkPlugins: [remarkMath], rehypePlugins: [rehypeKatex] },
  // The sitemap lists the routes Astro builds, without the search page.
  integrations: [mdx(), sitemap({ serialize, filter: (page) => !/\/(search)\/?$/.test(page) }), baseHref()],
});
