"""Task 1.2: token counts with tiktoken."""
import json
from data import ROOT, MESSAGES


def run():
    import tiktoken
    enc = tiktoken.get_encoding("o200k_base")
    manual = (ROOT / "data" / "appendix_a.txt").read_text(encoding="utf-8")
    english = "Hey! I want a 6m development loan for 12 months. My savings are 2.4m. How much do I pay each month?"
    out = {}
    for name, text in (("Appendix A", manual), ("M12 (mixed)", MESSAGES["M12"]), ("M12 in English", english)):
        n, words = len(enc.encode(text)), len(text.split())
        out[name] = {"tokens": n, "words": words, "tokens_per_word": round(n / words, 2)}
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "tokens.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    print(run())
