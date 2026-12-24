// Where a model generates (pixels, a latent, tokens): one name and one colour, shared by /models and /compare.
import { nodeById, allNodes, type GraphNode } from "./graph";

export type Space = { label: string; color: string; line: string; help: string };

// These hues differ from the topic colours in tokens.css, so that one colour does not mean both a topic and a space.
export const SPACES: Record<string, Space> = {
  "vae-latent": { label: "VAE latent", color: "light-dark(#1b6a8c, #74c3e4)", line: "line-vae-latent", help: "a smaller image made by an autoencoder that was trained only to rebuild pictures" },
  "aligned-vae-latent": { label: "Aligned VAE latent", color: "light-dark(#56700f, #b5cf62)", line: "line-aligned-vae-latent", help: "an autoencoder latent trained to agree with a pretrained vision encoder" },
  "representation-latent": { label: "Representation latent", color: "light-dark(#97358a, #ec9ade)", line: "line-representation-latent", help: "the features of a pretrained vision encoder such as DINOv2 or SigLIP, sometimes compressed or with extra detail" },
  "latent-and-pixels": { label: "Latent and pixels", color: "light-dark(#5b4bb0, #b3a7f5)", line: "line-latent-hybrid", help: "both spaces in one generator" },
  pixels: { label: "Pixels", color: "light-dark(#b03a1e, #f79b7d)", line: "line-pixel-space", help: "the image itself, with no autoencoder" },
  "discrete-tokens": { label: "Discrete tokens", color: "light-dark(#7a4a2b, #d9ab87)", line: "line-discrete-tokens", help: "a sequence of entries from a fixed codebook, like words" },
  "continuous-tokens": { label: "Continuous tokens", color: "light-dark(#7a4a2b, #d9ab87)", line: "line-continuous-tokens", help: "a sequence of latent patches, generated one group after another" },
  "tokens-then-latent": { label: "Tokens, then VAE latent", color: "light-dark(#7a4a2b, #d9ab87)", line: "line-discrete-tokens", help: "a language model writes tokens and a diffusion decoder turns them into the image" },
};

const BY_LINE: Record<string, string> = { ...Object.fromEntries(Object.entries(SPACES).map(([k, s]) => [s.line, k])), "line-discrete-tokens": "discrete-tokens", "line-latent-hybrid": "representation-latent", "line-cascaded-pixel": "pixels", "line-editing-vae-latent": "vae-latent", "line-editing-representation-latent": "representation-latent" };
const BY_CONCEPT: Record<string, string> = {
  "vae-latent": "vae-latent", "deep-compression-latent": "vae-latent", "semantic-latent": "representation-latent",
  "frozen-encoder": "representation-latent", "hybrid-semantic-detail": "representation-latent", pixels: "pixels",
  "continuous-tokens": "continuous-tokens", "multiscale-tokens": "discrete-tokens", "lookup-free-quantization": "discrete-tokens", vqvae: "discrete-tokens",
};
// ICEdit fine-tunes FLUX.1 Fill, which works in a VAE latent.
const BY_PAPER: Record<string, string> = { "icedit-2025": "vae-latent" };

const fromTags = (p?: GraphNode): string | null => {
  for (const id of p?.data.lines ?? []) if (BY_LINE[id]) return BY_LINE[id];
  for (const id of p?.data.axes?.representation ?? []) if (BY_CONCEPT[id]) return BY_CONCEPT[id];
  return null;
};

/** The space a benchmark result was generated in. */
export const spaceOfResult = (r: GraphNode): string | null => r.data.generates_in ?? fromTags(nodeById(r.data.paper));

/** The space of a paper's text-to-image model: from its recorded results first, then from its tags. */
export const spaceOfPaper = (p: GraphNode): string | null => {
  if (BY_PAPER[p.id]) return BY_PAPER[p.id];
  const own = allNodes().filter((r) => r.nodeType === "results" && r.data.paper === p.id && r.data.generates_in);
  const t2i = own.find((r) => r.data.benchmark === "geneval" || r.data.benchmark === "dpg-bench");
  return (t2i ?? own[0])?.data.generates_in ?? fromTags(p);
};
