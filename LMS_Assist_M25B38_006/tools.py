"""The four agent tools. The model reads each name, type hint and docstring to decide
when to call a tool and which arguments to send."""
import csv, json, re
from decimal import Decimal, ROUND_HALF_UP
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from data import ROOT, CLAUSES, MEMBERS

TOP_K = 5
TICKETS = ROOT / "results" / "tickets.csv"

# Added in retriever v2: common Luganda / local words mapped to manual words.
GLOSSARY = {
    "ssente": "savings account", "ezitereke": "savings", "okumanya": "account information",
    "njagala": "loan apply", "nsasula": "monthly repayment", "buli mwezi": "monthly",
    "looni": "loan", "okwewola": "loan borrow", "okuyingira": "join membership",
    "momo": "mobile money deposit", "borrow": "loan maximum amount", "join": "joining membership fee",
    "withdraw": "withdrawn savings notice", "rude": "complaint", "vote": "political advice",
    "balance": "account information verification",
    "urgently": "emergency loan processed", "hospital": "emergency loan medical",
    "tablets": "medical advice",
}

# Added in retriever v2: clauses that must travel together.
LINKS = {
    "A3.1": ["A3.4", "A3.5"], "A3.2": ["A2.1", "A3.4", "A3.5"],
    "A3.3": ["A2.1", "A2.2", "A2.3", "A3.5"], "A4.1": ["A4.2"], "A8.2": ["A8.1"],
}
RETRIEVER = "v2"                              # set to "v1" to reproduce the first design

_ids = list(CLAUSES)
_vectoriser = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
_matrix = _vectoriser.fit_transform([CLAUSES[i] for i in _ids])


def retrieve(query: str, k: int = TOP_K, version: str = None) -> list:
    """Top-k clause ids by TF-IDF cosine similarity. v2 also expands local words,
    adds linked clauses and always adds A9.2 (escalate if not answered)."""
    v2 = (version or RETRIEVER) == "v2"
    text = query.lower()
    if v2:
        text += " " + " ".join(v for w, v in GLOSSARY.items() if re.search(rf"\b{w}\b", text))
    scores = cosine_similarity(_vectoriser.transform([text]), _matrix)[0]
    ranked = sorted(zip(scores, _ids), key=lambda pair: -pair[0])
    found = [i for score, i in ranked[:k] if score > 0]
    if v2:
        for i in list(found):
            found += [j for j in LINKS.get(i, []) if j not in found]
        if "A9.2" not in found:
            found.append("A9.2")
    return found


def format_clauses(ids: list) -> str:
    return "\n".join(f"[{i}] {CLAUSES[i]}" for i in ids) or "(no matching clause)"


def search_policy(query: str) -> str:
    """Search the SACCO policy manual. Send an English query naming the topic.
    Returns the most relevant clauses with their clause numbers."""
    return format_clauses(retrieve(query))


def get_member_account(member_no: str, phone_last4: str) -> str:
    """Return a member's own account (savings, shares, loans, join date).
    Call only when the member typed BOTH their member number (like LMS-0457) and the
    last four digits of their registered phone (clause A8.2). Never guess either value.
    Returns an ERROR string if verification fails."""
    record = MEMBERS.get(member_no.strip().upper())
    if record is None or record["phone_last4"] != phone_last4.strip():
        # One message for both cases, so nobody can learn which member numbers exist.
        return "ERROR: verification failed (A8.2). Do not share any account information."
    return json.dumps({k: v for k, v in record.items() if k != "phone_last4"})


# product: (monthly rate, maximum months, fixed maximum amount, method, clause)
PRODUCTS = {
    "emergency": (Decimal("0.02"), 6, 1_000_000, "flat", "A3.1"),
    "school_fees": (Decimal("0.0125"), 12, None, "flat", "A3.2"),
    "development": (Decimal("0.015"), 24, 20_000_000, "reducing", "A3.3"),
}


def _ugx(value) -> int:
    return int(Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def compute_loan(product: str, amount: int, months: int) -> str:
    """Compute exact loan figures under clause A3. product is 'emergency', 'school_fees'
    or 'development'. amount is in UGX, months is the term. Always use this tool for loan
    figures. It does not check savings or membership length (clauses A2, A3)."""
    name = product.strip().lower().replace(" ", "_").replace("_loan", "")
    if name not in PRODUCTS:
        return "ERROR: product must be emergency, school_fees or development."
    rate, max_months, max_amount, method, clause = PRODUCTS[name]
    amount, months = int(amount), int(months)
    if amount <= 0 or not 1 <= months <= max_months:
        return f"ERROR: amount must be positive and term 1 to {max_months} months ({clause})."
    if max_amount and amount > max_amount:
        return f"ERROR: maximum for this product is UGX {max_amount:,} ({clause})."

    if method == "flat":
        interest = _ugx(amount * rate * months)
        figures = {"monthly_repayment": _ugx(Decimal(amount + interest) / months)}
    else:
        principal = Decimal(amount) / months
        balance, schedule, interest = Decimal(amount), [], 0
        for _ in range(months):
            charge = _ugx(balance * rate)
            schedule.append(_ugx(principal) + charge)
            interest += charge
            balance -= principal
        figures = {"principal_per_month": _ugx(principal), "first_repayment": schedule[0],
                   "last_repayment": schedule[-1], "schedule": schedule}

    fee = max(_ugx(amount * Decimal("0.01")), 10_000)
    insurance = _ugx(amount * Decimal("0.005"))
    figures.update(product=name, amount=amount, months=months, total_interest=interest,
                   total_repayable=amount + interest, processing_fee=fee, insurance=insurance,
                   amount_disbursed=amount - fee - insurance,
                   clauses=[clause, "A3.5"] + (["A3.4"] if method == "flat" else []))
    return json.dumps(figures)


def escalate_to_human(category: str, summary: str) -> str:
    """Create a ticket for a human officer. Use for complaints, missing mobile money,
    urgent or sensitive cases and anything the manual cannot answer. Returns the ticket number."""
    TICKETS.parent.mkdir(exist_ok=True)
    new = not TICKETS.exists()
    number = 1 if new else sum(1 for _ in csv.reader(TICKETS.open(encoding="utf-8")))
    ticket = f"LMS-T{number:04d}"
    clean = summary.strip()
    if clean[:1] in ("=", "+", "-", "@"):       # stop spreadsheet formula injection
        clean = "'" + clean
    with TICKETS.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if new:
            writer.writerow(["ticket", "category", "summary"])
        writer.writerow([ticket, category, clean])
    return ticket


FUNCTIONS = {f.__name__: f for f in (search_policy, get_member_account, compute_loan, escalate_to_human)}


def schema(function) -> dict:
    """Build the tool description sent to the model from the signature and docstring."""
    types = {str: "string", int: "integer"}
    params = {k: {"type": types[v]} for k, v in function.__annotations__.items() if k != "return"}
    return {"type": "function", "function": {
        "name": function.__name__, "description": " ".join(function.__doc__.split()),
        "parameters": {"type": "object", "properties": params, "required": list(params)}}}


SCHEMAS = [schema(f) for f in FUNCTIONS.values()]
