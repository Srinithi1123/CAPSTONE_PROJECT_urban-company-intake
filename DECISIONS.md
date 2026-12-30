# Architectural & Product Decisions

## Assumptions and decisions

### 1. Duplicate Window: 54 Minutes (Chosen) vs. 30, 60, or 120 Minutes (Rejected)
* **Decision:** Set the duplicate rejection window to **54 minutes** in either direction of an existing request's `created_at` timestamp (configurable via `DUPLICATE_WINDOW_MINUTES`, defaulting to `54`).
* **Evidence:** From `findings.py` (`findings.json`), 95% of true repeat requests before the March 18 cutoff (`duplicate_gap_p95_min`) arrived within **54 minutes** of the original request.
* **Rejected Options:**
  * **30 minutes:** Too narrow; would allow roughly half of genuine impatient repeat submissions between 31 and 54 minutes to slip through into the agent queue.
  * **60 or 120 minutes:** Slightly wider than necessary; increases the risk of blocking a legitimate follow-up request from the same customer after an hour has passed, whereas 54 minutes directly captures 95% of historical duplicates without over-blocking.

### 2. Fake AI Provider Logic (`LLM_PROVIDER=fake`)
* **Decision:** Built a deterministic, zero-network rule engine in `app/triage.py` that normalizes punctuation/whitespace, checks category keywords in strict policy precedence order (`salon` -> `ac_repair` -> `appliance_repair` -> `cleaning` -> `electrical` -> `plumbing`), handles common customer typos (`ca` for AC, `pankha`, `gesyer`, `sfaai`, `chingari`), and evaluates priority rules (`low` overrides like `"not urgent"` / `"urgent nahi hai"` checked before `urgent` triggers).
* **Language Detection:** Checks for common Hinglish vocabulary tokens (`chahiye`, `kal`, `paani`, `safai`, `abhi`, `nahi`, `hai`) so draft replies mirror the customer's language while staying under 300 characters and avoiding price promises.

### 3. Deep Dive Selection: Real Free LLM Providers Behind `LLM_PROVIDER`
* **Decision:** Implemented live HTTP integrations via `httpx` in `app/triage.py` for **Groq** (`llama-3.1-8b-instant`), **Google Gemini** (`gemini-2.0-flash`), and local **Ollama** (`llama3.2`), all sharing `PROMPT.md` and strict Pydantic schema validation (`TriageOut`) so malformed model outputs fail safely with HTTP `500` (`{"detail": "llm_error"}`).

### 4. Data Hygiene Assumptions in `findings.py`
* **Customer ID Normalization:** Stripped non-digit characters and zero-padded to 6 digits (`C000001`) so malformed IDs in `requests.csv` join cleanly against `customers.csv`.
* **SLA Unit Change Detection:** Detected the unit shift in `bookings.csv` (`first_response_min` switching from minutes to seconds on `slot_date = 2026-03-01`, where daily median urgent response jumped above 120) and divided values from `2026-03-01` onward by `60.0` before comparing against the 30-minute urgent SLA threshold.
