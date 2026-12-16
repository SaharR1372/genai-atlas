// The design axes every concept is placed on; shared by /axes and /axes/[axis].
export const AXES = [
  { axis: "representation", label: "Representation", section: "rae",
    blurb: "What space does the model actually generate in?" },
  { axis: "objective", label: "Objective", section: "generation",
    blurb: "What is the model trained to predict — noise, velocity, or the next token?" },
  { axis: "architecture", label: "Architecture", section: "generation",
    blurb: "What backbone turns the objective into a trainable network?" },
  { axis: "conditioning", label: "Conditioning & control", section: "editing",
    blurb: "How does text, a reference image, or a structural signal reach the generator?" },
  { axis: "training-signal", label: "Training signal", section: "unified",
    blurb: "What besides the base objective shapes what the model learns — data, auxiliary losses, reward models?" },
  { axis: "inference", label: "Inference", section: "generation",
    blurb: "What happens at sampling time to trade compute for quality?" },
  { axis: "evaluation", label: "Evaluation", section: "generation",
    blurb: "How do you know it works? The metrics and benchmarks papers report, what each one measures, and where it misleads." },
];
