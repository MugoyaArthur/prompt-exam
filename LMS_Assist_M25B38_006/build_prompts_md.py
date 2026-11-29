"""Builds prompts.md (D3) from the prompt files."""
from data import ROOT


def build():
    out = ["# LMS Assist prompt library", "Reg. No: M25B38/006",
           "The version number is in each file name. Few-shot blocks are inside the few-shot prompt."]
    for path in sorted((ROOT / "prompts").glob("*.txt")):
        name, version = path.stem.rsplit("_", 1)
        out += [f"\n## {name} ({version})", "````text", path.read_text(encoding="utf-8").strip(), "````"]
    (ROOT / "prompts.md").write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
