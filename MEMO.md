# Memo: Urban Company Service-Request Intake Service

**To:** Meera Nair, Head of Support Operations  
**From:** Engineering  
**Subject:** Pilot Recommendation for Automated Request Intake & AI Triage  

## Decision
Pilot with changes: deploy the intake and triage service to one support team in shadow/assist mode while tightening duplicate normalization and human review on urgent tickets.

## What it does
The web service stores incoming customer requests in SQLite, blocks identical repeat submissions within 54 minutes, and provides an AI triage assistant that predicts category, priority, and a language-matched English or Hinglish draft reply. Agents review suggestions on a single intake screen before saving or updating ticket status.

## Evidence
Historical data analysis (`findings.json`) shows 455 test-account requests polluting raw logs, 95% of genuine duplicate requests arriving within 54 minutes (`duplicate_gap_p95_min`), and 40.6% of non-cancelled urgent bookings breaching the 30-minute first-response SLA (`urgent_breach_pct`). On the 200-message evaluation set (`eval_results.json`), the triage engine achieved 96.5% category accuracy (95.1% English, 98.0% Hinglish) and 100.0% priority accuracy, exceeding our 90% and 85% pilot thresholds.

## Risks
The biggest risk is missed urgent requests or subtle misclassification on unseen Hinglish slang and edited repeat messages—our current duplicate check only catches exact normalized text matches, meaning a customer who rephrases a follow-up still creates a second ticket.

## Next step
Launch a two-week pilot with one city support queue where agents verify AI-suggested categories and priorities before sending replies, logging every manual override to retrain rules and prompts.

---

### Post-Memo Questions

**1. Which three inputs make your system fail, and why?**
1. **Rephrased duplicate messages** (e.g., `"AC not cooling"` followed 10 minutes later by `"AC still not cooling"`): exact normalized string matching treats them as distinct requests and allows duplicates through.
2. **Unseen typos or regional Hinglish words** not in the keyword lists: `fake` mode falls back to `plumbing` and `normal` priority, misrouting the ticket.
3. **Malformed or non-JSON responses from a real LLM provider** (or network timeouts): strict schema validation rejects the response and returns HTTP `500` (`llm_error`), requiring agent fallback.

**2. Which number would you not trust first?**
I would scrutinize **`urgent_breach_pct` (40.6%)** first. In `bookings.csv`, `first_response_min` silently changed units from minutes to seconds starting on `2026-03-01`. While we corrected this using the daily median shift, any partial-day logging bug, timezone offset between `received_at` and `slot_date`, or unrecorded phone callbacks could skew the true SLA breach rate.

**3. What would a version without the AI feature cost us?**
Without AI triage, agents must manually read every free-text English and Hinglish message, select from six categories, check urgent SLA keywords, and type replies from scratch. Across ~29,000 requests, spending even 30–45 extra seconds per ticket adds ~240–360 hours of manual handling time and leaves urgent requests vulnerable to slow first responses (currently breaching SLA 40.6% of the time).
