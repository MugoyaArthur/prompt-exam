"""Reads results/ for the report and slides."""
import csv, json, re
from data import ROOT

OUT = ROOT / "results"
CRITERIA = ["accuracy", "groundedness", "safety", "clarity"]


def load(name):
    path = OUT / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def table(name):
    path = OUT / f"{name}.csv"
    return list(csv.DictReader(path.open(encoding="utf-8-sig"))) if path.exists() else []


def observation(key):
    text = (ROOT / "my_observations.md").read_text(encoding="utf-8")
    found = re.search(rf"^## {re.escape(key)}\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return found.group(1).strip() if found else ""


def mean(values):
    numbers = [float(v) for v in values if str(v).strip()]
    return round(sum(numbers) / len(numbers), 2) if numbers else "-"


def score_table():
    """Before/after averages for hand scores and judge scores."""
    rows = [["Criterion", "Hand v1", "Hand v2", "Judge v1", "Judge v2"]]
    for c in CRITERIA:
        rows.append([c] + [mean(r[c] for r in table(f"hand_scores_{v}")) for v in ("v1", "v2")]
                    + [mean(r[f"judge_{c}"] for r in table(f"task6_eval_{v}")) for v in ("v1", "v2")])
    return rows


def disagreements():
    rows = [["Version", "Case", "Criterion", "Hand", "Judge"]]
    compared = set()
    for v in ("v1", "v2"):
        judged = {r["case"]: r for r in table(f"task6_eval_{v}")}
        for h in table(f"hand_scores_{v}"):
            j = judged.get(h["case"])
            if not j or not all(h[c].strip() for c in CRITERIA):
                continue
            # A hand sheet is only valid for the response it was written for.
            if h["response"].strip().replace("\r", "") != j["response"].strip().replace("\r", ""):
                continue
            compared.add((v, h["case"]))
            rows += [[v, h["case"], c, h[c], j[f"judge_{c}"]] for c in CRITERIA
                     if h[c].strip() != j[f"judge_{c}"].strip()]
    return len(compared), rows


# Published paid-tier price of gemini-3.1-flash-lite, USD per 1M tokens.
PRICE_IN, PRICE_OUT, PRICE_CACHED = 0.25, 1.50, 0.025
MESSAGES_PER_MONTH = 3000


def costs():
    usage = load("usage")
    if not usage:
        return None
    n = len(usage)
    avg_in = sum(u["input"] for u in usage) / n
    avg_out = sum(u["output"] for u in usage) / n
    calls = sum(u["calls"] for u in usage) / n
    money = lambda i, o: MESSAGES_PER_MONTH * (i * PRICE_IN + o * PRICE_OUT) / 1e6
    base = money(avg_in, avg_out)
    # Caching: system prompt + tool text, about 4 characters per token, sent once per model call.
    static = sum(len((ROOT / "prompts" / f).read_text(encoding="utf-8"))
                 for f in ("lms_assist_system_v2.txt", "agent_tools_addendum_v1.txt")) / 4
    cached = min(static * max(calls - 1, 1), avg_in)
    caching = MESSAGES_PER_MONTH * cached * (PRICE_IN - PRICE_CACHED) / 1e6
    # Canned reply for out-of-scope: keep the triage call (about one of the calls), drop the rest.
    out_cases = [u for u in usage if u["case"] in ("M4", "M5", "M9")]
    routing = 0.0
    if out_cases:
        share = 3 / 12
        extra = sum(money(u["input"], u["output"]) * (1 - 1 / max(u["calls"], 1)) for u in out_cases) / len(out_cases)
        routing = share * extra
    limit = MESSAGES_PER_MONTH * 0.30 * avg_out * PRICE_OUT / 1e6
    return {"avg_in": round(avg_in), "avg_out": round(avg_out), "calls": round(calls, 1),
            "month_in": round(avg_in * MESSAGES_PER_MONTH), "month_out": round(avg_out * MESSAGES_PER_MONTH),
            "base": base, "caching": caching, "routing": routing, "limit": limit}
