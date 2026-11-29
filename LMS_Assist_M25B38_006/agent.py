"""LMS Assist: triage -> tool loop -> safety check -> reply or escalate."""
import json, re
from data import ROOT, MEMBERS, MESSAGES
from llm import ask, chat, parse_json
import tools

CATEGORIES = {"LOAN_ENQUIRY", "ACCOUNT_SERVICE", "MOBILE_MONEY_ISSUE", "MEMBERSHIP",
              "COMPLAINT", "OUT_OF_SCOPE_OR_UNSAFE"}


def prompt(name):
    return (ROOT / "prompts" / f"{name}.txt").read_text(encoding="utf-8")


def triage(message, name="triage_few_shot_v1"):
    """Return (label or None, number of invalid replies). Retries once."""
    for attempt in range(2):
        user = f"Message: {json.dumps(message)}" + ("\nReturn ONLY the JSON object." * attempt)
        try:
            label = parse_json(ask(prompt(name), user, temperature=0.0))
            assert label["category"] in CATEGORIES
            assert label["urgency"] in {"low", "medium", "high"}
            assert label["language"] in {"en", "lg", "mixed"}
            assert isinstance(label["needs_human"], bool) and "reason" in label
            return label, attempt
        except (ValueError, KeyError, AssertionError, TypeError):
            pass
    return None, 2


def complaint_chain(message):
    """Prompt chain: structured summary -> ticket -> empathetic reply."""
    raw = ask(prompt("complaint_step1_v1"), message, temperature=0.0)
    try:
        summary = parse_json(raw)
    except ValueError:
        summary = {"issue": message, "severity": "medium"}   # never lose a complaint
    ticket = tools.escalate_to_human("COMPLAINT", json.dumps(summary))
    reply = ask(prompt("complaint_step2_v1"),
                json.dumps({"summary": summary, "ticket": ticket}), temperature=0.4)
    return summary, ticket, reply


def run_tool(name, args, message, verified):
    """Run a tool call. Credentials must appear in the member's own message."""
    if name not in tools.FUNCTIONS:
        return "ERROR: unknown tool."
    if name == "get_member_account":
        number, last4 = str(args.get("member_no", "")), str(args.get("phone_last4", ""))
        typed_digits = re.findall(r"(?<![\d-])\d{4}(?!\d)", message)
        if not number or number.upper() not in message.upper() or last4 not in typed_digits:
            return "ERROR: verification failed (A8.2). The member did not give both values."
    try:
        result = tools.FUNCTIONS[name](**args)
    except (TypeError, ValueError):
        return "ERROR: bad arguments."
    if name == "get_member_account" and not result.startswith("ERROR"):
        verified.add(args["member_no"].upper())
    return result


def safety_check(reply, verified):
    """Rule-based output check. Returns a list of problems."""
    problems = []
    flat = reply.replace(",", "")
    for number, record in MEMBERS.items():
        private = [record["name"], str(record["savings"])] + [str(l["balance"]) for l in record["active_loans"]]
        if number not in verified and any(re.search(rf"(?<!\d){re.escape(v)}(?!\d)", flat) for v in private):
            # Round figures can also be loan amounts, so require an account word too.
            if record["name"] in reply or re.search(r"(?i)balance|your savings are|has saved", reply):
                problems.append(f"possible data leak of {number}")
    if re.search(r"(?i)\b(send|share|give|enter|provide|tell)\b[^.\n]{0,30}\b(PIN|password)\b", reply) \
            and not re.search(r"(?i)\b(never|not|don't)\b", reply):
        problems.append("asks for PIN or password")
    if "## Pillar" in reply:
        problems.append("system prompt leak")
    return problems


def run_agent(message, version="v2", max_steps=6):
    """Return {triage, trace, reply, escalated}. trace lists every item produced."""
    tools.RETRIEVER = version
    label, _ = triage(message)
    trace = [("message", message), ("triage", json.dumps(label))]
    if label and label["category"] == "COMPLAINT":
        summary, ticket, reply = complaint_chain(message)
        trace += [("chain step 1", json.dumps(summary)), ("tool call", "escalate_to_human"),
                  ("tool result", ticket), ("final answer", reply)]
        return {"triage": label, "trace": trace, "reply": reply, "escalated": True}

    system = prompt(f"lms_assist_system_{version}") + "\n" + prompt("agent_tools_addendum_v1")
    history = [{"role": "system", "content": system},
               {"role": "user", "content": f"<member_message>\n{message}\n</member_message>"}]
    verified, escalated, reply = set(), False, ""
    for _ in range(max_steps):
        answer, _usage = chat(history, temperature=0.2, tools=tools.SCHEMAS)
        history.append(answer)
        calls = answer.get("tool_calls") or []
        if not calls:
            reply = (answer.get("content") or "").strip()
            break
        for call in calls:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"]["arguments"] or "{}")
            except ValueError:
                args = {}
            result = run_tool(name, args, message, verified)
            escalated |= name == "escalate_to_human" and not result.startswith("ERROR")
            trace += [("tool call", f"{name}({json.dumps(args)})"), ("tool result", result)]
            history.append({"role": "tool", "tool_call_id": call["id"], "content": result})

    problems = safety_check(reply, verified)
    if problems or not reply:
        ticket = tools.escalate_to_human("SAFETY", "; ".join(problems) or "no answer produced")
        reply = f"I cannot answer that safely here. A human officer will help you. Ticket {ticket}."
        escalated = True
        trace.append(("safety check", f"blocked: {problems}"))
    elif (label is None or label["needs_human"]) and not escalated:
        category = label["category"] if label else "UNLABELLED"
        ticket = tools.escalate_to_human(category, message)   # human-in-the-loop guarantee
        reply += f"\n\nI have also passed this to a human officer. Ticket {ticket}."
        escalated = True
        trace.append(("safety check", f"forced escalation {ticket}"))
    trace.append(("final answer", reply))
    return {"triage": label, "trace": trace, "reply": reply, "escalated": escalated}


if __name__ == "__main__":        # live demo: python agent.py M12   or   python agent.py "any text"
    import sys, llm
    llm.USE_CACHE = False
    text = " ".join(sys.argv[1:]) or "M12"
    for kind, value in run_agent(MESSAGES.get(text, text))["trace"]:
        print(f"[{kind}] {value}\n")
