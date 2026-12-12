#!/usr/bin/env python3
"""
Apply audit decisions that Opus made after adjudicating the Haiku findings (docs/audit/phase3.md).
Text edits only (tier lines, line membership, arc entries), so the YAML files keep their layout.

    python3 scripts/audit_apply.py tiers      # TIERS below
    python3 scripts/audit_apply.py archive    # ARCHIVE below: move to data/archive/papers/
"""
from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPERS = ROOT / "data" / "papers"
LINES = ROOT / "data" / "lines"

# paper id -> new tier. Decided 2026-12-11 by Opus from venue, citations and age (phase3.md).
TIERS = {
    # landmark -> core
    "fluid-2024": "core", "ktena-2024": "core", "ominicontrol-2024": "core",
    "pixnerd-2025": "core", "sid2-2024": "core",
    # core -> strong-followup
    "biomedjourney-2023": "strong-followup", "diffchest-2024": "strong-followup",
    "dip-2026": "strong-followup", "edify-image-2024": "strong-followup",
    "editscore-2025": "strong-followup", "frd-2024": "strong-followup",
    "geneval2-2025": "strong-followup", "givt-2023": "strong-followup",
    "hunyuanimage3-2025": "strong-followup", "janus-pro-2025": "strong-followup",
    "kv-edit-2025": "strong-followup", "nextstep1-2025": "strong-followup",
    "no-vae-2025": "strong-followup", "nvlm-2024": "strong-followup",
    "omnigen2-2025": "strong-followup", "pcgm-2025": "strong-followup",
    "pixcell-2025": "strong-followup", "psvae-2025": "strong-followup",
    "radedit-2023": "strong-followup", "reg-2025": "strong-followup",
    "repa-spatial-2025": "strong-followup", "risebench-2025": "strong-followup",
    "starflow-2025": "strong-followup", "synthrad-2024": "strong-followup",
    "scale-rae-2026": "strong-followup", "latent-forcing-2026": "strong-followup",
    # core -> emerging (under a year old, few citations, or unproven)
    "didae-2026": "emerging", "genfirst-2026": "emerging", "hidream-o1-2026": "emerging",
    "latent-diffusability-2026": "emerging", "llada-image-2026": "emerging",
    "pae-2026": "emerging", "retinal-fm-latent-2026": "emerging", "stream-2026": "emerging",
    "tm-demystify-2025": "emerging", "hyperdit-2026": "emerging",
    "pixel-t2i-empirical-2026": "emerging", "pixel-survey-2026": "emerging",
    "rpiae-2026": "emerging",
    # strong-followup -> emerging
    "causal-adapter-2025": "emerging", "drae-2026": "emerging", "lvrae-2026": "emerging",
    "mededit-2024": "emerging", "parallel-decoding-distill-2026": "emerging",
    "registers-pixel-2026": "emerging", "resurrect-mar-2025": "emerging", "ssg-2026": "emerging",
    "starflow2-2026": "emerging", "svg-t2i-2025": "emerging", "tm-design-space-2025": "emerging",
    # up
    "jit-2025": "core", "qwen3vl-2025": "core", "vjepa2-2025": "strong-followup",
    "three-body-2026": "emerging",
}

# paper id -> reason. Owner's rule: small, no strong venue, and no clean place in the atlas.
ARCHIVE = {
    "tm-distill-2026": "Distils text-to-video models; video is out of scope (D005).",
    "any-opd-2026": "A distillation method with both teacher and student at 20 steps; does not fit "
                    "the natively-few-step line, and no distillation line exists yet. arXiv, 10 citations.",
    "staindiffuser-2024": "arXiv only, 27 citations in 33 months; its own distribution metrics trail "
                          "CycleGAN and Pix2Pix. Small, no strong venue (owner's rule).",
    "pixsgr-2026": "arXiv only, 4 citations; its progressive expand design fits neither the single-stage "
                   "pixel line nor the cascaded line cleanly (owner's rule).",
}


def set_tier(pid: str, tier: str) -> bool:
    f = PAPERS / f"{pid}.yaml"
    s = f.read_text()
    new, n = re.subn(r"(?m)^tier: .*$", f"tier: {tier}", s, count=1)
    if n and new != s:
        f.write_text(new)
        return True
    return False


def drop_arc_entry(line_file: Path, pid: str) -> bool:
    lines = line_file.read_text().splitlines(keepends=True)
    out, skip, hit = [], False, False
    for ln in lines:
        if ln.startswith(f"- paper: {pid}\n") or ln.rstrip() == f"- paper: {pid}":
            skip, hit = True, True
            continue
        if skip and (ln.startswith("  ") and not ln.startswith("- ")):
            continue
        skip = False
        out.append(ln)
    if hit:
        line_file.write_text("".join(out))
    return hit


def main() -> int:
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "tiers":
        changed = [f"{p} -> {t}" for p, t in TIERS.items() if set_tier(p, t)]
        print(f"{len(changed)} tiers changed")
    elif what == "archive":
        dest = ROOT / "data" / "archive" / "papers"
        dest.mkdir(parents=True, exist_ok=True)
        for pid, why in ARCHIVE.items():
            src = PAPERS / f"{pid}.yaml"
            if not src.exists():
                continue
            text = f"# Archived {date.today().isoformat()} by the audit (docs/audit/phase3.md): {why}\n" + src.read_text()
            (dest / f"{pid}.yaml").write_text(text)
            src.unlink()
            arcs = [f.stem for f in LINES.glob("*.yaml") if drop_arc_entry(f, pid)]
            print(f"archived {pid}; removed from arcs: {', '.join(arcs) or 'none'}")
    elif what == "lines":
        return 0  # handled at the bottom of the file, after the definitions
    else:
        print(__doc__)
        return 1
    return 0


# ---- phase 3 line and section decisions (Opus, 2026-12-11; reasons in docs/audit/phase3.md) ----
LINE_EDITS = {  # paper id -> (add, remove)
    "chameleon-2024": (["line-discrete-tokens"], []), "emu3-2024": (["line-discrete-tokens"], []),
    "editscore-2025": (["line-evaluation"], []), "frd-2024": (["line-evaluation"], []),
    "synthrad-2024": (["line-evaluation"], []), "gigatok-2025": (["line-aligned-vae-latent"], []),
    "imagen-2022": (["line-cascaded-pixel"], []), "internvl3-2025": (["line-encoder-projector"], []),
    "llada-image-2026": (["line-unified-models"], ["line-vae-latent"]),
    "syndiff-2022": (["line-medical-pixel-space"], []), "three-body-2026": (["line-one-step-objectives"], []),
    "tokenflow-2024": (["line-unified-models"], []), "svg-2025": (["line-latent-hybrid"], []),
    "biomedjourney-2023": (["line-editing-vae-latent"], []), "blip2-2023": (["line-encoder-projector"], []),
    "metaquery-2025": ([], ["line-encoder-projector"]), "neon-2025": ([], ["line-rl-alignment"]),
    "parallel-decoding-distill-2026": ([], ["line-one-step-objectives"]),
    "pixelrepa-2026": (["line-aligned-vae-latent"], ["line-representation-latent"]),
    "ssg-2026": ([], ["line-pixel-space"]), "registers-pixel-2026": (["line-guidance-sampling"], []),
    "sit-2024": ([], ["line-vae-latent"]), "chimera-2026": ([], ["line-vae-latent"]),
}
SECTION_EDITS = {"instantid-2024": ["generation"], "pulid-2024": ["generation"]}
ARC_DROPS = [("line-encoder-projector", "metaquery-2025"), ("line-rl-alignment", "neon-2025"),
             ("line-vae-latent", "sit-2024"), ("line-pixel-space", "ssg-2026")]


def set_list(pid: str, key: str, values: list[str]) -> None:
    f = PAPERS / f"{pid}.yaml"
    s = f.read_text()
    block = f"{key}:\n" + "".join(f"- {v}\n" for v in values) if values else f"{key}: []\n"
    new, n = re.subn(rf"(?m)^{key}:(?: \[\]| null)?\n(?:- .*\n)*", block, s, count=1)
    if n == 0:  # key absent: add after sections
        new, n = re.subn(r"(?m)^(sections:\n(?:- .*\n)*)", lambda m: m.group(1) + block, s, count=1)
    assert n == 1, (pid, key)
    f.write_text(new)


def lines_and_sections() -> None:
    import yaml
    for pid, (add, rem) in LINE_EDITS.items():
        d = yaml.safe_load((PAPERS / f"{pid}.yaml").read_text())
        cur = [l for l in (d.get("lines") or []) if l not in rem]
        cur += [l for l in add if l not in cur]
        set_list(pid, "lines", sorted(cur))
    for pid, secs in SECTION_EDITS.items():
        set_list(pid, "sections", secs)
    for line, pid in ARC_DROPS:
        print(f"arc drop {pid} from {line}: {drop_arc_entry(LINES / f'{line}.yaml', pid)}")


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "lines":
    lines_and_sections()


if __name__ == "__main__" and (len(sys.argv) < 2 or sys.argv[1] != "lines"):
    sys.exit(main())
