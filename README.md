# Urban Company Service-Request Intake Service

A lightweight FastAPI and SQLite service for ingesting customer home-service requests in English and Hinglish, rejecting duplicate submissions within a data-backed 54-minute window, and triaging messages into categories, priorities, and draft replies.

## Setup & Installation

1. **Create and activate a virtual environment (Python 3.11+):**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
