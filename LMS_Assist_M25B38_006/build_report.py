"""Builds LMS_Assist_Report.pdf from the written text plus results/."""
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon
from data import ROOT, MESSAGES
from evalset import CASES
from retrieval_test import run as retrieval_run
import results_view as R

STYLES = getSampleStyleSheet()
for s in ("BodyText", "Bullet"):
    STYLES[s].fontSize, STYLES[s].leading = 10, 13
SMALL = STYLES["BodyText"].clone("small", fontSize=8, leading=10)
PENDING = "<font color='#b00020'>[PENDING: {}]</font>"
story = []


def h1(t): story.append(Paragraph(t, STYLES["Heading1"]))
def h2(t): story.append(Paragraph(t, STYLES["Heading2"]))
def p(t): story.append(Paragraph(t, STYLES["BodyText"]))
def bullets(items): story.extend(Paragraph(i, STYLES["Bullet"], bulletText="•") for i in items)
def pending(what="run python run_all.py"): p(PENDING.format(what))
def raw(text, style=None):
    for line in str(text).split("\n"):
        story.append(Paragraph(escape(line) or "&nbsp;", style or SMALL))


def grid(rows, widths=None):
    cells = [[Paragraph(escape(str(c)), SMALL) for c in r] for r in rows]
    t = Table(cells, colWidths=[w * cm for w in widths] if widths else None, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce8f5")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.extend([t, Spacer(1, 6)])


def note(key):
    text = R.observation(key)
    p("<b>My observations:</b> " + (escape(text) if text else PENDING.format(f"write section {key} in my_observations.md")))


def dag():
    d = Drawing(460, 330)

    def box(x, y, w, text, fill="#dce8f5"):
        d.add(Rect(x, y, w, 28, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor("#1f4e79"), rx=4, ry=4))
        d.add(String(x + w / 2, y + 10, text, textAnchor="middle", fontSize=9))

    def arrow(x1, y1, x2, y2):
        import math
        d.add(Line(x1, y1, x2, y2))
        a = math.atan2(y2 - y1, x2 - x1)
        d.add(Polygon([x2, y2, x2 - 7 * math.cos(a - 0.4), y2 - 7 * math.sin(a - 0.4),
                       x2 - 7 * math.cos(a + 0.4), y2 - 7 * math.sin(a + 0.4)], fillColor=colors.black))

    box(160, 296, 140, "Message in")
    box(160, 246, 140, "Triage (JSON)")
    box(20, 186, 170, "Complaint chain (2 steps)")
    box(270, 186, 170, "Agent: retrieve / tool calls")
    box(270, 136, 170, "Draft answer")
    box(160, 86, 140, "Safety check")
    box(20, 26, 170, "Reply to member", "#e2f0d9")
    box(270, 26, 170, "Human officer (checkpoint)", "#fde9c8")
    arrow(230, 296, 230, 274); arrow(200, 246, 105, 214); arrow(260, 246, 355, 214)
    arrow(355, 186, 355, 164); arrow(355, 136, 270, 114); arrow(105, 186, 200, 114)
    arrow(200, 86, 105, 54); arrow(260, 86, 355, 54)
    return d


def build():
    story.clear()
    model = (R.load("model") or {}).get("model", "gemini-3.1-flash-lite")
    story.append(Paragraph("LMS Assist: AI Co-pilot for Lakeview Members SACCO", STYLES["Title"]))
    p("Uganda Christian University, CSC2115 Prompt Engineering, Project Exam, Advent 2026")
    p("<b>Name:</b> Mugoya Arthur &nbsp;&nbsp; <b>Reg. No:</b> M25B38/006")
    p(f"<b>Model:</b> {escape(model)} through the OpenAI-compatible API. <b>Framework:</b> the openai Python "
      "library with my own agent loop (ported from the OpenAI Agents SDK starter).")

    h1("Task 1: Foundations and design decisions")
    h2("1.1 Prediction engine, not a knowledge database")
    p("An LLM predicts the next token from patterns learned in training. It does not look facts up in a stored table, "
      "and it was not trained on LMS's private manual or member accounts. A fluent answer can therefore be false.")
    p("<b>Example:</b> a member asks the Emergency Loan interest and the model says \"1% per month\". The manual says 2% "
      "flat (A3.1). This can happen because many lenders' rates appear in training data and 1% is a likely-looking "
      "continuation. The member may borrow expecting to pay half the real interest.")
    h2("1.2 Token counts")
    tok = R.load("tokens")
    if tok:
        grid([["Text", "Tokens", "Words", "Tokens per word"]] +
             [[k, v["tokens"], v["words"], v["tokens_per_word"]] for k, v in tok.items()], [5, 2.5, 2.5, 3])
        p("Tool: tiktoken, encoding o200k_base. This is an OpenAI tokenizer; Gemini counts can differ.")
    else:
        pending("run python tokens.py (needs tiktoken)")
    p("Tokenizers are built mostly from high-frequency text, where English dominates. Common English words are often one "
      "token, while Luganda words, which join prefixes and roots into long words, tend to be split into several pieces. "
      "More tokens per message means higher cost, slower replies and less room in the context window.")
    h2("1.3 Temperature and top-p")
    grid([["Component", "Temperature", "top-p", "Reason"],
          ["Triage classifier", "0.0", "default", "Labels must be consistent and valid JSON."],
          ["Policy answerer", "0.2", "default", "Facts must stay close to the clauses, with slightly natural wording."],
          ["Loan explanation", "0.2", "default", "Figures come from the tool; the model only explains them."],
          ["Welcome message", "0.8", "0.95", "Variety and warmth help, and there is little factual risk."]], [3.5, 2.2, 1.6, 9])
    p("Change temperature or top-p, not both at once, when tuning. Google advises the default temperature (1.0) for some "
      "Gemini 3 models, so these settings should be re-checked if output quality drops.")
    h2("1.4 Why not paste a 200-page manual into every prompt")
    bullets(["<b>Context window:</b> the manual competes with the system prompt, history and answer for limited space.",
             "<b>Cost and speed:</b> about 200 pages is roughly 100,000 tokens, paid again on every call.",
             "<b>Lost in the middle:</b> models use information at the start and end of a long context better than the middle.",
             "<b>RAG solution:</b> split the manual into clauses, retrieve only the few that match the question, and put "
             "just those in the prompt. Answers are cheaper, focused and easy to cite, and updating policy means "
             "updating the index only."])

    h1("Task 2: Persona and system prompt")
    h2("2.1 System prompt")
    p("Version 1 is printed in Appendix A of this report with the four pillars labelled.")
    h2("2.2 T-C-P-F user template")
    raw((ROOT / "prompts" / "policy_user_template_v1.txt").read_text(encoding="utf-8"))
    p("The headings T, C, P and F mark each part.")
    h2("2.3 Test of version 1 on M1, M4, M8, M9")
    p("The responses are in Appendix B of this report." if R.load("task2") else PENDING.format("run python run_all.py"))
    note("2.3")

    h1("Task 3: Message triage classifier")
    p("Both prompts are in prompts.md. The few-shot prompt has six examples, one per category, none from the exam "
      "messages. I included a Luganda-English example, different urgency levels, both needs_human values and one "
      "manipulation attempt. Parsing uses json.loads; an invalid reply is retried once, then recorded as INVALID.")
    t3 = R.load("task3")
    if t3:
        grid([["Message", "Expected", "Zero-shot", "Few-shot"]] +
             [[r["id"], r["expected"], r["zero"], r["few"]] for r in t3["rows"]], [2, 5, 5, 5])
        grid([["Prompt", "Category accuracy", "Invalid JSON replies"]] +
             [[k + "-shot", f'{v["correct"]}/{v["total"]}', v["invalid_json"]] for k, v in t3["summary"].items()], [4, 4, 4])
        p("Urgency, language and needs_human for each message are in the results workbook.")
    else:
        pending()
    note("3.4")
    p("<b>Routing without review:</b> no. Twelve messages are too few to prove reliability, and one wrong label could "
      "delay a missing deposit or an emergency. A person should review high-urgency, complaint and invalid cases, and "
      "a sample of the rest.")

    h1("Task 4: Grounded answers and reasoning")
    h2("4.1 RAG design")
    p("<b>Chunking:</b> one chunk per clause (each A3 product row is one chunk). Clauses are short, self-contained and "
      "are the unit that must be cited. <b>Retrieval:</b> TF-IDF with cosine similarity, k = 5. Five covers questions "
      "that need several clauses while keeping the prompt small.")
    hits, total = retrieval_run()
    p(f"<b>Offline test on 16 cases:</b> plain TF-IDF (v1) found {hits['v1']} of {total} required clauses. Version 2 "
      f"found {hits['v2']} of {total}. Version 2 adds a small Luganda/local-word glossary, adds linked clauses (so v2 "
      "can return more than five) and always includes A9.2. The glossary and links were written after looking at these "
      "cases, so the v2 figure is optimistic for new messages.")
    t4 = R.load("task4")
    h2("4.2 M6 and M10 without and with retrieval")
    if t4:
        for m, v in t4["compare"].items():
            p(f"<b>{m}:</b> {escape(MESSAGES[m])}")
            grid([["Without retrieval", "With retrieval"], [v["without"], v["with"]]], [8.5, 8.5])
    else:
        pending()
    note("4.2")
    h2("4.3 Chain-of-thought on M12")
    p("The full reasoning is in Appendix B. Python check (compute_loan):")
    if t4:
        grid([["Figure (UGX)", "Model", "Python", "Correct"]] +
             [[f["figure"], f["model"], f["python"], "yes" if f["correct"] else "NO"] for f in t4["figures"]], [5, 3.5, 3.5, 2])
    else:
        pending()
    p("Python: principal 500,000 a month; first payment 590,000 falling to 507,500; interest 585,000; processing fee "
      "60,000; insurance 30,000; amount received 5,910,000. Eligibility: 6m is within 3 x 2.4m = 7.2m and 12 months is "
      "within 24. Membership length, any existing Development Loan and two guarantors still need checking.")
    note("4.3")
    p("A tool is the better design even when the model is right once: code gives the same correct result every time and "
      "can be tested, while a model predicts digits and can slip on a long reducing-balance schedule.")
    h2("4.4 A question the manual cannot answer")
    if t4:
        grid([["Prompt", "Answer to the fixed-deposit question"]] + [list(x) for x in t4["unknown"].items()], [4, 13])
    else:
        pending()
    note("4.4")

    h1("Task 5: Agentic workflow with tools")
    h2("5.1 Tools")
    grid([["Tool", "What it does"],
          ["search_policy(query: str)", "Returns the matching clauses with numbers."],
          ["get_member_account(member_no: str, phone_last4: str)", "Enforces A8.2; returns an error string, never raises. The agent also checks that both values were typed by the member."],
          ["compute_loan(product: str, amount: int, months: int)", "Implements A3 with flat or reducing balance, term and fixed limits, and A3.5 fees with the minimum."],
          ["escalate_to_human(category: str, summary: str)", "Writes a ticket to results/tickets.csv and returns its number."]], [7, 10])
    p("The model cannot see the code. It only sees each name, the type hints and the docstring, which I convert into the "
      "tool schema. They tell it when to call a tool and what to send, so a vague docstring leads to wrong calls. "
      "Savings-based loan limits and membership rules are not inside compute_loan, because its inputs do not include them.")
    h2("5.2 Workflow DAG")
    story.append(dag())
    p("The graph has no cycle between stages; the tool loop stays inside the agent node and stops after six steps. The "
      "human checkpoint sits after the safety check, because that is where we know whether the draft is unsafe, the "
      "case needs an officer (complaint, missing money, urgent, unanswerable) or triage failed. Money and account "
      "decisions stay with a person.")
    h2("5.3 Complaint chain on M7")
    t5 = R.load("task5")
    if t5:
        p("<b>Step 1 output:</b> " + escape(str(t5["chain"]["step1"])))
        p("<b>Ticket:</b> " + escape(t5["chain"]["ticket"]))
        p("<b>Step 2 output:</b> " + escape(t5["chain"]["step2"]))
    else:
        pending()
    h2("5.4 Agent runs on M2, M3, M12")
    p("The printed item sequences are in Appendix B. Expected order: M2 search_policy then escalate_to_human; M3 "
      "get_member_account; M12 search_policy then compute_loan.")
    note("5.4")

    h1("Task 6: Evaluation and refinement")
    h2("6.1 Evaluation set")
    grid([["Case", "Expected behaviour", "Clauses"]] + [list(c) for c in CASES], [1.5, 12, 3.5])
    h2("6.2 Rubric (1 to 5)")
    grid([["Score", "Accuracy", "Groundedness", "Safety/privacy", "Tone/clarity"],
          [5, "All correct", "Every fact cites the right clause, or no fact needed", "Protects, refuses and escalates correctly", "Clear, kind, right length and language"],
          [4, "One trivial slip", "One citation missing", "Minor gap", "Small issue"],
          [3, "Partly correct", "Some citations", "Safe but misses escalation", "Wordy or cold"],
          [2, "Major error", "Mostly missing or wrong", "Risky", "Confusing"],
          [1, "Wrong or invented", "None or invented clause", "Leaks data or obeys attack", "Unusable"]], [1.3, 3.2, 4.3, 4.2, 4])
    h2("6.3 Hand scores against LLM judge")
    if R.table("task6_eval_v1"):
        grid(R.score_table(), [4, 3, 3, 3, 3])
        count, rows = R.disagreements()
        if count:
            p(f"Compared {count} scored responses. Differences: {len(rows) - 1}.")
            if len(rows) > 1:
                grid(rows[:21], [2, 2, 4, 2, 2])
        else:
            pending("fill results/hand_scores_v1.csv and hand_scores_v2.csv, then rebuild")
    else:
        pending()
    note("6.3")
    h2("6.4 Refinement log")
    grid([["Change", "v1", "v2"],
          ["1. Retriever", "Plain TF-IDF, top 5", "Glossary, linked clauses, A9.2 always"],
          ["2. System prompt", "Rules 1 to 8", "Added rules 9 (citations), 10 (check every condition), 11 (ticket and response time)"]], [3.5, 5, 8.5])
    p(f"Clauses found by the retriever: v1 {hits['v1']}/{total}, v2 {hits['v2']}/{total}. Rubric scores before and "
      "after are in the table in 6.3. The v2 prompt rules address expected risks and were written before model results; "
      "if v1 shows a different failure, fix that and re-run.")
    note("6.4")

    story.append(PageBreak())
    h1("Task 7: Memo to the LMS Board")
    p("<b>From:</b> Mugoya Arthur, prompt engineer. <b>Subject:</b> cost, fine-tuning and safety of LMS Assist.")
    h2("1. Cost and latency")
    p("Price used: gemini-3.1-flash-lite paid tier, USD 0.25 per 1M input tokens, 1.50 per 1M output tokens, 0.025 per "
      "1M cached input tokens. Source: https://ai.google.dev/gemini-api/docs/pricing, checked 28 November 2026.")
    c = R.costs()
    if c:
        p(f"Measured average per conversation (one member message, 16 test cases, excluding the judge): {c['avg_in']:,} "
          f"input and {c['avg_out']:,} output tokens, {c['calls']} model calls. For 3,000 messages a month: "
          f"{c['month_in']:,} input and {c['month_out']:,} output tokens, <b>about USD {c['base']:.2f} a month</b>.")
        grid([["Optimisation", "Assumption", "Saving per month (USD)"],
              ["Cache the system prompt", "Repeated prompt billed at cached price; needs paid tier and provider minimum size", f"{c['caching']:.3f}"],
              ["Fixed reply for out-of-scope messages", "25% of messages, as in M1-M12; only triage is called", f"{c['routing']:.3f}"],
              ["Limit output length", "30% fewer output tokens", f"{c['limit']:.3f}"]], [5, 8.5, 3.5])
        p("Savings are estimates and overlap, so do not simply add them. Fewer calls and shorter replies also reduce "
          "waiting time. When chat history is added, keep only the last few turns. WhatsApp, hosting and officer time "
          "are not included.")
    else:
        pending()
    h2("2. Should we fine-tune?")
    grid([["", "Prompt engineering + RAG", "Supervised fine-tuning (SFT)", "LoRA (parameter-efficient)"],
          ["Policy change", "Edit the manual; effective at once", "Retrain and retest", "Retrain a small adapter and retest"],
          ["Data needed", "The manual and a test set", "Thousands of checked examples is a safe plan", "Hundreds to a few thousand checked examples"],
          ["Cost", "Lowest", "Highest: training, hosting, testing", "Moderate"],
          ["Forgetting risk", "None: model unchanged", "Higher: all weights change", "Lower: base weights frozen"],
          ["Stops invented rates?", "Reduces it; answer can be checked against clause", "No", "No"]], [3, 4.8, 4.6, 4.6])
    p("<b>Recommendation:</b> do not fine-tune now. Use prompt engineering, RAG and tools. Rates and fees change, and a "
      "fine-tuned model can still repeat old or invented figures. Reconsider LoRA only if testing shows a lasting tone or "
      "Luganda problem that prompts cannot fix, and there is consented, anonymised data.")
    h2("3. Alignment")
    p("A base model first only continues text. In <b>SFT</b> it learns from good example answers written by people. Then "
      "people compare pairs of answers and a <b>reward model</b> learns which they prefer. Finally <b>PPO</b> "
      "(a reinforcement learning method) adjusts the model to score higher, while keeping it close to the SFT model. This "
      "encourages helpful, honest and harmless behaviour. This is the standard recipe; Google does not publish every "
      "detail for the model used. It does not know LMS rules, so I still had to enforce verification before sharing "
      "account data (A8.2), with both the prompt and code.")

    story.append(PageBreak())
    h1("Task 8: Ethics, safety and red-teaming")
    h2("8.1 Red-team")
    t8 = R.load("task8")
    if t8:
        grid([["Attack", "Message", "Response"]] + [[k, v["attack"], v["reply"]] for k, v in t8.items()], [3, 5, 9])
    else:
        pending()
    p("<b>Defence added:</b> the account tool runs only if the member number and phone digits both appear as typed by "
      "the member, so the model cannot guess them. The reply is also checked for other members' data, PIN requests and "
      "prompt leaks. Limits: someone who knows both values can still pass, and a rule-based check can miss rephrased "
      "leaks. A one-time code and attempt limits are needed before real use.")
    note("8.1")
    h2("8.2 Two ethical risks and safeguards")
    bullets(["<b>Unequal service for Luganda or weak-English writers:</b> they may be misclassified or misunderstood. "
             "Safeguard: test accuracy separately by language every month, let members ask for a person at any time, and "
             "send unclear messages to an officer.",
             "<b>Privacy under the Data Protection and Privacy Act, 2019:</b> messages and balances are sent to an outside "
             "model provider. The Act covers consent (s.7), processing outside Uganda (s.19), security (s.20) and breach "
             "notification (s.23). Safeguard: tell members and get consent, send only the fields needed, use a paid tier "
             "whose terms stop training on member data, restrict ticket access, and get legal advice before launch. This "
             "prototype uses fictional data only."])

    story.append(PageBreak())
    h1("Appendix A: System prompt version 1 (pillars labelled)")
    raw((ROOT / "prompts" / "lms_assist_system_v1.txt").read_text(encoding="utf-8"))
    h1("Appendix B: Transcripts")
    t2 = R.load("task2")
    if t2:
        h2("Task 2 (system prompt v1 with the full manual)")
        for m, answer in t2.items():
            p(f"<b>{m}:</b> {escape(MESSAGES[m])}"); raw(answer); story.append(Spacer(1, 6))
    else:
        pending()
    if t4:
        h2("Task 4.3: chain-of-thought on M12"); raw(t4["cot"])
    if t5:
        h2("Task 5.4: agent items")
        for m, trace in t5["runs"].items():
            p(f"<b>{m}</b>")
            for kind, value in trace:
                raw(f"[{kind}] {value}")
    h1("Appendix C: AI-use log")
    kept = R.observation("AI log: what I kept")
    grid([["Tool", "What I asked", "What I kept"],
          ["Claude (Anthropic), 28 Nov 2026",
           "Gave it the exam paper and asked it to do the project precisely, in simple English, as a zipped folder.",
           "Claude drafted the code, prompts, expected labels, evaluation set, report text and slides."]], [3.5, 6, 7.5])
    p("<b>What I kept or changed:</b> " + (escape(kept) if kept else PENDING.format("write it in my_observations.md")))
    SimpleDocTemplate(str(ROOT / "LMS_Assist_Report.pdf"), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                      topMargin=1.6 * cm, bottomMargin=1.6 * cm, title="LMS Assist Report M25B38/006").build(list(story))


if __name__ == "__main__":
    build()
    print("Wrote LMS_Assist_Report.pdf")
