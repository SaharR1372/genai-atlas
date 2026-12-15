import { defineConfig } from "astro/config";
import mdx from "@astrojs/mdx";
import sitemap from "@astrojs/sitemap";
import baseHref from "./base-href.mjs";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";

// See docs/blueprint.md section 5 (Decision D002) for the stack rationale.
// Astro's own major version has moved past the "Astro 5" the blueprint assumed when
// written pre-release; we track current stable (see DECISIONS.md D011).
//
// Published as a GitHub Pages project site (D024), which serves from a sub-path. The
// source keeps writing root-absolute links; `baseHref` prefixes them at build time.
// Override both when moving to a custom domain: set site to the domain and base to "/".
export default defineConfig({
  site: process.env.SITE_URL ?? "https://saharr1372.github.io",
  base: process.env.SITE_BASE ?? "/genai-atlas",
  trailingSlash: "ignore",
    // A public research site should be discoverable; the sitemap is generated from
  // the same routes Astro builds, so it cannot drift from what actually exists.
  // Concept explanations carry equations ($...$ inline, $$...$$ display), rendered to HTML at build time.
  markdown: { remarkPlugins: [remarkMath], rehypePlugins: [rehypeKatex] },
  integrations: [mdx(), sitemap(), baseHref()],
});
