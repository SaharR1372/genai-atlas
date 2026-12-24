// The design axes every concept is placed on; shared by /axes and /axes/[axis].
export const AXES = [
  { axis: "representation", label: "Representation", section: "rae",
    blurb: "What space does the model actually generate in?" },
  { axis: "objective", label: "Objective", section: "generation",
    blurb: "What is the model trained to do (predict the noise, the velocity or the next token, or fool a discriminator), and at which noise levels?" },
  { axis: "architecture", label: "Architecture", section: "generation",
    blurb: "What network does the work, and how do text and image tokens share it?" },
  { axis: "conditioning", label: "Conditioning & control", section: "editing",
    blurb: "How does text, a reference image, a mask, or a structural signal reach the generator?" },
  { axis: "training-signal", label: "Training signal", section: "unified",
    blurb: "What else teaches the model: a pretrained encoder, a teacher, better captions, or human preferences? The options also include ways to train such an encoder." },
  { axis: "inference", label: "Inference", section: "generation",
    blurb: "How is a trained model sampled: which guidance, which solver, how many steps?" },
  { axis: "evaluation", label: "Evaluation", section: "generation",
    blurb: "How do you know it works? The metrics and benchmarks that papers report, and what each one measures. Open one to see where it misleads." },
];

// Reading order inside each axis, from the basic option to the ones built on it.
// A concept that is not listed here follows the listed ones, by name.
const ORDER = [
  "transformer-and-vit", "lora",
  "pixels", "vae-latent", "vqvae", "lookup-free-quantization", "multiscale-tokens", "continuous-tokens",
  "deep-compression-latent", "frozen-encoder", "semantic-latent", "hybrid-semantic-detail",
  "diffusion-objective", "noise-schedule-design", "flow-matching", "timestep-shift", "interpolant-framework",
  "consistency-models", "mean-velocity", "transition-matching", "gan", "drifting", "raster-ar",
  "masked-token-prediction", "next-scale-ar", "diffusion-loss-ar", "normalizing-flow",
  "unet", "dit", "position-encoding", "mmdit", "single-stream-dit", "dit-dh", "mixed-attention-mask", "mixture-of-transformers", "vlm-visual-connector",
  "cross-attention", "joint-attention", "adaln-modulation", "clip-text-encoder", "t5-text-encoder",
  "vlm-text-encoder", "native-token-conditioning", "query-bridge", "sequence-concat", "adapter-conditioning",
  "decoupled-cross-attention", "subject-personalization", "identity-preserving-conditioning", "mask-based-editing", "instruction-based-editing", "prompt-rewriting-and-search",
  "deterministic-sampling", "diffusion-ode-solvers", "classifier-guidance", "cfg", "inversion", "attention-control",
  "representation-alignment", "synthetic-captions", "few-step-distillation", "direct-preference-optimization", "online-rl",
  "contrastive-pretraining", "masked-image-modeling", "self-distillation",
  "fid", "inception-score", "generative-precision-recall", "reconstruction-metrics", "clip-score",
  "detector-compositional-eval", "vqa-alignment-score", "preference-reward-score", "mllm-judge-score", "nfe", "linear-probe", "vlm-benchmarks",
];
export function byReadingOrder(a: { id: string; data: any }, b: { id: string; data: any }): number {
  const rank = (id: string) => { const i = ORDER.indexOf(id); return i < 0 ? ORDER.length : i; };
  return rank(a.id) - rank(b.id) || String(a.data.name).localeCompare(String(b.data.name));
}
