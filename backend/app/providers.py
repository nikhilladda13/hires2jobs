"""AI provider router: Gemini, Groq and Claude, used in combination.

Each task has an order of providers. The first one with a key is tried; if it
fails (rate limit, bad JSON, outage) the next one is tried. Defaults:

  parse, tailor, build  -> Gemini first  (long documents, careful writing)
  review, answer        -> Groq first    (short and fast, good for autofill)

Keys (backend/.env):   GEMINI_API_KEY, GROQ_API_KEY, ANTHROPIC_API_KEY (any or all)
Models:                GEMINI_MODEL, GROQ_MODEL, H2J_MODEL (Claude)
Overrides:             AI_PROVIDER=gemini         put one provider first for every task
                       AI_ROUTE_TAILOR=groq,gemini custom order for one task
"""
import json
import os

from pydantic import BaseModel, ValidationError

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
CLAUDE_MODEL = os.environ.get("H2J_MODEL", "claude-opus-5-5")

DEFAULT_ROUTES = {
    "parse": ["gemini", "claude", "groq"],
    "tailor": ["gemini", "claude", "groq"],
    "build": ["gemini", "claude", "groq"],
    "review": ["groq", "gemini", "claude"],
    "answer": ["groq", "gemini", "claude"],
}


class AIUnavailable(Exception):
    pass


def has_key(p: str) -> bool:
    e = os.environ.get
    return bool({
        "gemini": e("GEMINI_API_KEY") or e("GOOGLE_API_KEY"),
        "groq": e("GROQ_API_KEY"),
        "claude": e("ANTHROPIC_API_KEY") or e("ANTHROPIC_AUTH_TOKEN") or e("H2J_AI") == "1",
    }.get(p))


def configured() -> list[str]:
    return [p for p in ("gemini", "groq", "claude") if has_key(p)]


def route(task: str) -> list[str]:
    custom = os.environ.get(f"AI_ROUTE_{task.upper()}")
    order = [x.strip() for x in custom.split(",")] if custom else list(DEFAULT_ROUTES.get(task, ["gemini", "groq", "claude"]))
    first = os.environ.get("AI_PROVIDER")
    if first:
        order = [first] + [p for p in order if p != first]
    for p in ("gemini", "groq", "claude"):  # anything not listed goes last as a fallback
        if p not in order:
            order.append(p)
    return [p for p in order if has_key(p)]


def models() -> dict[str, str]:
    return {"gemini": GEMINI_MODEL, "groq": GROQ_MODEL, "claude": CLAUDE_MODEL}


# ---------------- clients ----------------
_clients: dict = {}


def _gemini(system: str, prompt: str, schema: type[BaseModel], max_tokens: int) -> BaseModel:
    from google import genai
    from google.genai import types
    if "gemini" not in _clients:
        _clients["gemini"] = genai.Client(api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    resp = _clients["gemini"].models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0.3,
            max_output_tokens=max_tokens,
        ),
    )
    if isinstance(resp.parsed, schema):
        return resp.parsed
    return schema.model_validate_json(resp.text or "")


def _groq(system: str, prompt: str, schema: type[BaseModel], max_tokens: int) -> BaseModel:
    from groq import Groq
    if "groq" not in _clients:
        _clients["groq"] = Groq(api_key=os.environ["GROQ_API_KEY"])
    sys = (system + "\n\nReply with only a JSON object that matches this JSON Schema exactly "
           "(every required field present, no extra keys):\n" + json.dumps(schema.model_json_schema()))
    messages = [{"role": "system", "content": sys}, {"role": "user", "content": prompt}]
    for attempt in range(2):  # one retry with the validation error shown to the model
        resp = _clients["groq"].chat.completions.create(
            model=GROQ_MODEL, messages=messages, response_format={"type": "json_object"},
            temperature=0.3, max_completion_tokens=min(max_tokens, 8000),
        )
        text = resp.choices[0].message.content or ""
        try:
            return schema.model_validate_json(text)
        except ValidationError as e:
            if attempt:
                raise
            messages += [{"role": "assistant", "content": text},
                         {"role": "user", "content": f"That JSON did not match the schema: {str(e)[:800]}. Send corrected JSON only."}]


def _claude(system: str, prompt: str, schema: type[BaseModel], max_tokens: int, effort: str) -> BaseModel:
    import anthropic
    if "claude" not in _clients:
        _clients["claude"] = anthropic.Anthropic()
    resp = _clients["claude"].beta.messages.parse(
        model=CLAUDE_MODEL,
        max_tokens=max_tokens,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": effort},
        system=system,
        messages=[{"role": "user", "content": prompt}],
        output_format=schema,
    )
    if resp.stop_reason == "refusal":
        raise AIUnavailable("Claude declined this request")
    if resp.stop_reason == "max_tokens" or resp.parsed_output is None:
        raise AIUnavailable("Claude response was incomplete")
    return resp.parsed_output


def ask(task: str, system: str, prompt: str, schema: type[BaseModel], effort: str = "low",
        max_tokens: int = 16000) -> tuple[BaseModel, str]:
    """Run a task on the first provider that works. Returns (result, provider name)."""
    order = route(task)
    if not order:
        raise AIUnavailable("No AI key configured. Add GEMINI_API_KEY and/or GROQ_API_KEY to backend/.env.")
    errors = []
    for p in order:
        try:
            if p == "gemini":
                return _gemini(system, prompt, schema, max_tokens), p
            if p == "groq":
                return _groq(system, prompt, schema, max_tokens), p
            if p == "claude":
                return _claude(system, prompt, schema, max_tokens, effort), p
        except Exception as e:  # try the next provider
            errors.append(f"{p}: {e.__class__.__name__}: {str(e)[:200]}")
    raise AIUnavailable("All AI providers failed - " + " | ".join(errors))
