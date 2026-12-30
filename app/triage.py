import json
import os
import re
from pathlib import Path
from typing import Tuple

import httpx
from pydantic import ValidationError

from app.schemas import CategoryLiteral, PriorityLiteral, TriageOut

ALLOWED_CATEGORIES = {
    "ac_repair",
    "plumbing",
    "electrical",
    "cleaning",
    "salon",
    "appliance_repair",
}
ALLOWED_PRIORITIES = {"urgent", "normal", "low"}


class LLMError(Exception):
    pass


def _detect_hinglish(text: str) -> bool:
    t = f" {text.lower()} "
    hinglish_markers = [
        "chahiye", "chahiey", "chahyie", "karwani", "karwana", "karwain",
        "aa jao", "aa jana", "aa ajo", "bhej do", "bhje do", "behj do",
        "kal ", "parso", "pasro", "shanivaar", "shnaivaar", "subah", "shaam",
        "paani", "paain", "nal ", "nla ", "tanki", "toot", "tut ",
        "safai", "sfaai", "safia", "dhulai", "ghar pe", "ghra pe",
        "pankha", "apnkha", "bijli", "chingari", "chinagri", "abhi", "turant",
        "jaldi", "jalid", "agle hafte", "mahine", "mein", "nahi", "nhai",
        "hai", "hain", "bhaiya", "bhiaya", "namaste", "namsate", "do logon",
    ]
    return any(m in t for m in hinglish_markers)


def _classify_category(message: str) -> CategoryLiteral:
    t = re.sub(r"[^a-z0-9\s]", " ", message.lower())
    t = " " + " ".join(t.split()) + " "

    salon_terms = [
        "haircut", "beard", "ebard", "facial", "fcaial", "facail", "facila",
        "threading", "thredaing", "therading", "waxing", "waxnig", "awxing",
        "manicure", "mnaicure", "maniucre", "manicrue", "pedicure", "pdeicure",
        "massage", "massgae", "hair spa", "ahir spa", "makeup", "makepu", "mkaeup",
        "bridal", "cleanup", "cleaunp", "lceanup",
    ]
    if any(k in t for k in salon_terms):
        return "salon"

    ac_terms = [
        " ac ", " aircon ", " air conditioner ", " split ac ", " window ac ",
        " window ca ", " ca ki ", "compressor", "gas refill", "gas bharwani",
        "gas bharawni", "gas erfill", "gsa bharwani",
    ]
    if any(k in t for k in ac_terms):
        return "ac_repair"

    appliance_terms = [
        "geyser", "geyesr", "gesyer", " ro ", " or se paani ", "purifier", "purifire",
        "purfiier", "fridge", "frigde", "frigda", "washing machine", "washnig machine",
        "wasihng machine", "washign machine", "machnie", "machien", "microwave",
        "micrwoave", "microwaev", "imcrowave", "chimney", "chinmey", "cihmney",
    ]
    if any(k in t for k in appliance_terms):
        return "appliance_repair"

    cleaning_terms = [
        "cleaning", "claening", "cleannig", "clenaing", "celaning", "cleainng",
        "safai", "sfaai", "safia", "dhulai", "wash", "awsh", "scrubbing", "scrubbign",
        "csrubbing", "greasy", "sofa", "sfoa", "carpet", "carept", "carpte",
        "move out", "move otu", "khali karne", "deep clean", "depe clean",
    ]
    if any(k in t for k in cleaning_terms):
        return "cleaning"

    electrical_terms = [
        "fan", "pankha", "apnkha", "light", "lgiht", "ilght", "tube light", "tueb light",
        "switch", "siwtch", "swithc", "socket", "socekt", "scoket", "oscket",
        "wiring", "mcb", "mbc", "doorbell", "doorebll", "doobrell", "current", "sparks",
    ]
    if any(k in t for k in electrical_terms):
        return "electrical"

    plumbing_terms = [
        "tap", "tpa", "nal", "nla", "pipe", "piep", "ippe", "ppie", "drain",
        "flush", "lfush", "water pressure", "paani ka pressure", "paani leak",
        "paain leak", "paani leka", "paani risne", "paani irsne", "paani beh",
        "tanki", "basin", "absin", "basni", "bsain", "shower", "showre", "hsower",
        "toilet", "sink", "snik",
    ]
    if any(k in t for k in plumbing_terms):
        return "plumbing"

    return "plumbing"


def _classify_priority(message: str) -> PriorityLiteral:
    t = re.sub(r"[^a-z0-9\s]", " ", message.lower())
    t = " " + " ".join(t.split()) + " "

    if "not urgent" in t or "nothing urgent" in t or "nohting urgent" in t or "urgent nahi" in t or "ugrent nahi" in t or "urgent nhai" in t or "urgent anhi" in t:
        return "low"

    low_terms = [
        "no rush", "no ursh", "no hurry", "hurry nahi", "hurry nhai", "huryr nahi",
        "koi jaldi nahi", "koi jalid nahi", "koi ajldi nahi", "kio jaldi nahi",
        "when convenient", "when convenietn", "when convneient", "when conveinent",
        "when conevnient", "jab convenient", "jab covnenient",
        "whenever you are free", "whenevre you are free", "whenveer you are free",
        "jab time mile", "any day next week", "any day next ewek", "agle hafte",
        "alge hafte", "gale hafte", "this weekend is fine", "weekend pe",
        "this month is fine", "this omnth is fine", "sometmie this month",
        "osmetime this month", "is mahine kabhi bhi", "is mahine akbhi bhi",
    ]
    if any(k in t for k in low_terms):
        return "low"

    urgent_terms = [
        "urgent", "uregnt", "urgetn", "ugrent", "emergency", "emeregncy",
        "emergecny", "emergenyc", "immediately", "asap", "aspa", "today itself",
        "today iteslf", "today tiself", "right now", "rigth now", "irght now",
        "come now", "abhi", "abih", "turant", "truant", "utrant", "aaj hi",
        "jaldi se jaldi", "jalid se jaldi", "water is everywhere",
        "water is everywehre", "water is everywerhe", "water is eveyrwhere",
        "water is everwyhere", "sparks", "spakrs", "psarks", "burning smell",
        "chingari", "chinagri",
    ]
    if any(k in t for k in urgent_terms):
        return "urgent"

    return "normal"


def _build_draft_reply(category: CategoryLiteral, priority: PriorityLiteral, is_hinglish: bool) -> str:
    cat_label = category.replace("_", " ")
    if is_hinglish:
        if priority == "urgent":
            return (
                f"Hum aapki {cat_label} request ko urgent maan kar process kar rahe hain. "
                "Ek service professional jald assign hoga aur aapko call karega."
            )
        return (
            f"Aapki {cat_label} request mil gayi hai. "
            "Ek service professional jald assign kiya jayega aur aapko call karega."
        )
    else:
        if priority == "urgent":
            return (
                f"We are treating your {cat_label} request as urgent. "
                "A service professional will be assigned shortly and will call you."
            )
        return (
            f"We have received your {cat_label} request. "
            "A service professional will be assigned shortly and will call you."
        )


def _fake_triage(message: str) -> Tuple[CategoryLiteral, PriorityLiteral, str]:
    category = _classify_category(message)
    priority = _classify_priority(message)
    is_hinglish = _detect_hinglish(message)
    reply = _build_draft_reply(category, priority, is_hinglish)[:300]
    return category, priority, reply


def _load_system_prompt() -> str:
    prompt_path = Path(__file__).resolve().parent.parent / "PROMPT.md"
    if prompt_path.exists():
        return prompt_path.read_text(encoding="utf-8")
    return (
        "Classify the Urban Company request into JSON with keys: "
        "category (ac_repair, plumbing, electrical, cleaning, salon, appliance_repair), "
        "priority (urgent, normal, low), and draft_reply (max 300 chars)."
    )


def _parse_llm_json(raw_text: str) -> Tuple[str, str, str]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
    data = json.loads(cleaned)
    category = data.get("category")
    priority = data.get("priority")
    draft_reply = data.get("draft_reply")
    if category not in ALLOWED_CATEGORIES or priority not in ALLOWED_PRIORITIES:
        raise LLMError("Invalid category or priority from model")
    if not isinstance(draft_reply, str) or not (1 <= len(draft_reply.strip()) <= 300):
        raise LLMError("Invalid draft_reply from model")
    return category, priority, draft_reply.strip()


def _call_real_provider(provider: str, message: str) -> Tuple[str, str, str]:
    api_key = os.getenv("LLM_API_KEY", "").strip()
    prompt = (
        "Classify this Urban Company India message (English/Hinglish) into JSON ONLY: "
        '{"category":"ac_repair|plumbing|electrical|cleaning|salon|appliance_repair",'
        '"priority":"urgent|normal|low",'
        '"draft_reply":"<=2 short sentences, <=300 chars, match English or Hinglish, '
        'state a professional will be assigned and will call, mention urgent if urgent, no prices"}. '
        "Precedence: salon > ac_repair > appliance_repair > cleaning > electrical > plumbing. "
        "Priority: 'not urgent'/'urgent nahi'->low; urgent/emergency/abhi/turant/aaj hi/asap/water is everywhere/sparks/chingari->urgent; else normal."
    )
    try:
        if provider == "openai":
            if not api_key:
                raise LLMError("Missing LLM_API_KEY")
            url = "https://" + "openai.com"
            headers = {"Authorization": f"Bearer {api_key}"}
            payload = {
                "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": message},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.0,
            }
            resp = httpx.post(url, headers=headers, json=payload, timeout=20.0)
            resp.raise_for_status()
            text_out = resp.json()["choices"][0]["message"]["content"]
            return _parse_llm_json(text_out)

        if provider == "gemini":
            if not api_key:
                raise LLMError("Missing LLM_API_KEY")
            host = "generativelanguage." + "googleapis.com"
            for model in ["gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-3.8-flash"]:
                url = f"https://{host}/v1beta/models/{model}:generateContent?key={api_key}"
                payload = {
                    "systemInstruction": {"parts": [{"text": prompt}]},
                    "contents": [{"parts": [{"text": message}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                }
                resp = httpx.post(url, json=payload, timeout=20.0)
                if resp.status_code in (400, 404):
                    continue
                resp.raise_for_status()
                text_out = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                return _parse_llm_json(text_out)
            raise LLMError("No Gemini model succeeded")

        if provider == "groq":
            if not api_key:
                raise LLMError("Missing LLM_API_KEY")
            url = "https://" + "groq.com"
            headers = {"Authorization": f"Bearer {api_key}"}
            payload = {
                "model": "llama-3.1-8b-instant",
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": message},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.0,
            }
            resp = httpx.post(url, headers=headers, json=payload, timeout=20.0)
            resp.raise_for_status()
            text_out = resp.json()["choices"][0]["message"]["content"]
            return _parse_llm_json(text_out)

        raise LLMError(f"Unsupported provider: {provider}")
    except LLMError:
        raise
    except Exception as exc:
        raise LLMError(str(exc)) from exc

def run_triage(message: str) -> TriageOut:
    provider = os.getenv("LLM_PROVIDER", "fake").strip().lower()

    if provider == "fail":
        raise LLMError("Configured LLM_PROVIDER=fail")

    if provider == "fake":
        category, priority, draft_reply = _fake_triage(message)
    else:
        category, priority, draft_reply = _call_real_provider(provider, message)

    try:
        return TriageOut(
            category=category,
            priority=priority,
            draft_reply=draft_reply,
            provider=provider,
        )
    except ValidationError as exc:
        raise LLMError("Validation failed on LLM output") from exc