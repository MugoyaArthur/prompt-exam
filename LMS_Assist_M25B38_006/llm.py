"""One small wrapper for any OpenAI-compatible API (Gemini, OpenAI, Ollama).
Responses are cached on disk so a re-run does not spend quota again."""
import hashlib, json, os, time
from data import ROOT

MODEL = os.getenv("LLM_MODEL", "gemini-3.1-flash-lite")
BASE_URL = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
PAUSE = float(os.getenv("LLM_PAUSE", "5"))   # seconds between calls (free-tier limits)
CACHE = ROOT / "results" / "cache"
USAGE = []                                    # token usage of every call in this process
USE_CACHE = True                              # the live demo turns this off
_client = None


def client():
    global _client
    if _client is None:
        from openai import OpenAI
        key = os.getenv("LLM_API_KEY")
        if not key:
            raise SystemExit("Set the LLM_API_KEY environment variable first (see README).")
        _client = OpenAI(api_key=key, base_url=BASE_URL)
    return _client


def chat(messages, temperature=0.2, tools=None, max_tokens=1500):
    """Return (assistant_message_dict, usage_dict)."""
    request = dict(model=MODEL, messages=messages, temperature=temperature, max_tokens=max_tokens)
    if tools:
        request["tools"] = tools
    key = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()[:24]
    path = CACHE / f"{key}.json"
    if USE_CACHE and path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
    else:
        api = client()
        for attempt in range(5):
            try:
                time.sleep(PAUSE)
                response = api.chat.completions.create(**request)
                break
            except Exception as error:          # rate limit or network problem
                if attempt == 4:
                    raise
                print(f"  API error ({type(error).__name__}), retrying...")
                time.sleep(20 * (attempt + 1))
        usage = response.usage
        saved = {
            "message": response.choices[0].message.model_dump(exclude_none=True),
            "usage": {"input": usage.prompt_tokens, "output": usage.total_tokens - usage.prompt_tokens},
        }
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    USAGE.append(saved["usage"])
    return saved["message"], saved["usage"]


def ask(system, user, temperature=0.2):
    messages = [{"role": "system", "content": system}] if system else []
    messages.append({"role": "user", "content": user})
    return (chat(messages, temperature)[0].get("content") or "").strip()


def parse_json(text):
    """Strict parse. Only a surrounding markdown code fence is removed."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("not a JSON object")
    return value
