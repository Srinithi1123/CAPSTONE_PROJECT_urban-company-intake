# Service Specification: Urban Company Service-Request Intake Service

## 1. User Stories & Acceptance Criteria

### Support Agent
* **Story 1 (Triage incoming messages):** As a support agent, I want to paste a customer's English or Hinglish message into the intake form and click Triage so that I immediately get a suggested category, priority, and policy-compliant draft reply.
  * **Acceptance Criteria:**
    * Submitting a valid message (5–500 chars) to `POST /triage` returns HTTP `200` with `category` (one of the 6 allowed categories), `priority` (`urgent`, `normal`, or `low`), `draft_reply` (1–300 chars in the same language as the input), and `provider`.
    * The UI displays a loading indicator while the request is in flight and renders the result fields (`#result-category`, `#result-priority`, `#result-reply`) or a readable error (`#error-box`).
* **Story 2 (Save and review requests):** As a support agent, I want to save triaged or newly received requests with customer ID and PIN code and view the latest queue so that requests persist across restarts.
  * **Acceptance Criteria:**
    * `POST /requests` persists the record in SQLite and returns HTTP `201` with `status="open"` and `category`, `priority`, `draft_reply` set to `null`.
    * `GET /requests?limit=20&offset=0` returns `{"total": n, "items": [...]}` ordered by `created_at DESC, id DESC`.
* **Story 3 (Update triage fields and status):** As a support agent, I want to apply the triaged category, priority, and draft reply to a saved request and advance its status from `open` -> `in_progress` -> `done`.
  * **Acceptance Criteria:**
    * `PUT /requests/{id}` updates provided non-null fields while preserving omitted or `null` optional fields.
    * Attempting to transition a `done` request back to `open` or `in_progress` returns HTTP `400` with `{"detail": "invalid_transition"}` without modifying the record.
    * Transitioning `done` -> `done` is allowed and returns HTTP `200`.

### Customer
* **Story 4 (Duplicate prevention):** As a customer waiting for a technician, if I resend the same message within the duplicate window, the system should reject the repeat so agents are not flooded with duplicate tickets.
  * **Acceptance Criteria:**
    * A `POST /requests` with the same `customer_id` and normalized message (lowercased, trimmed, collapsed whitespace) within the configured duplicate window (in either direction of an existing request's `created_at`) returns HTTP `400` with `{"detail": "duplicate_request"}`.
    * Identical messages outside the duplicate window or from a different `customer_id` succeed with HTTP `201`.

---

## 2. Data Model (`service_requests` table)

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key, Auto-increment | Internal numeric request ID |
| `customer_id` | String(20) | Not Null, 1–20 chars | Customer identifier |
| `message` | String(500) | Not Null, 5–500 chars | Raw customer request text (English/Hinglish) |
| `pin_code` | String(6) | Not Null, `^[1-9][0-9]{5}$` | 6-digit Indian PIN code |
| `status` | String(20) | Not Null, Default `"open"` | `open`, `in_progress`, or `done` |
| `created_at` | DateTime (UTC) | Not Null, whole-second precision | Timestamp formatted as `YYYY-MM-DDTHH:MM:SSZ` |
| `category` | String(30) | Nullable, Default `None` | `ac_repair`, `plumbing`, `electrical`, `cleaning`, `salon`, `appliance_repair` |
| `priority` | String(10) | Nullable, Default `None` | `urgent`, `normal`, or `low` |
| `draft_reply` | String(300) | Nullable, Default `None` | Suggested support response (1–300 chars) |

---

## 3. API Endpoints

| Method | Path | Success Code | Error Codes & Details | Description |
|---|---|---|---|---|
| `GET` | `/health` | `200 OK` | — | Returns `{"status": "ok"}` |
| `POST` | `/requests` | `201 Created` | `400 duplicate_request`, `422` (validation) | Creates a new open request |
| `GET` | `/requests` | `200 OK` | `422` (bad query params) | Lists requests (`total`, `items`) with `limit` & `offset` |
| `GET` | `/requests/{id}` | `200 OK` | `404 request_not_found` | Fetches a single request by ID |
| `PUT` | `/requests/{id}` | `200 OK` | `404 request_not_found`, `400 invalid_transition`, `422` | Updates status and optional triage fields |
| `POST` | `/triage` | `200 OK` | `500 llm_error`, `422` (validation) | Classifies message and drafts reply without saving |

---

## 4. Out of Scope
* User authentication, authorization, login screens, or role-based access control.
* `DELETE` endpoints for requests.
* Asynchronous message queues, background workers, or webhook notifications.
* Cloud deployment, live hosting URLs, or frontend build toolchains.
