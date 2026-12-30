@"
# AI Log

## Tools
- Google Gemini: Provided the Python, FastAPI, HTML/JS, and pytest code along with markdown drafts, while I created the files and executed all terminal setup, testing, and Git commands on my PC.

## Chat logs

Tool: Google Gemini
Stage: Stage 1, Stage 2, and Stage 3
Used for: Getting the code for findings.py, the FastAPI + SQLite intake service, the English/Hinglish triage engine, pytest tests, and markdown docs while I ran all commands locally.
My key prompts:
1. "Kindly help me generate the capstone project on the Urban Company service-request intake service based on the project brief and data files."
2. "Provide a step-by-step guide for setting up and running the project locally on my PC."
3. "I have already executed pip install -r requirements.txt, yet pytest is still not recognized."

What you gave:
1. You provided the code for findings.py, the FastAPI + SQLite intake service, the English/Hinglish triage engine, pytest tests, and the project markdown files.
2. You gave a step-by-step guide so I could set up my folder, virtual environment, and dependencies and run findings.py, eval.py, and pytest myself.
3. You helped me check why pytest was missing after I ran pip install, pointing out that requirements.txt was empty/unsaved before I ran the install commands.

Corrections:
- I told you I had already executed pip install -r requirements.txt, which revealed that requirements.txt had not been saved to disk yet.
- I showed you that git was not recognized when I ran git init, so you gave me the command to install Git and refresh PATH.
- I asked you to give instructions one step at a time so I could execute each command before moving on.

## One catch
In tests/test_api.py, running bare `pytest -v` on Windows failed with `ModuleNotFoundError: No module named 'app'` because the repo root was not in `sys.path`.
I found it when I executed `pytest -v` in my terminal and hit a test collection error.
I ran `python -m pytest -v` (and added `pytest.ini` with `pythonpath = .`) so all 7 tests passed.
"@ | Set-Content -Encoding utf8 AI_LOG.md


Tools : Google Gemini : Provided the Python, FastAPI, HTML/JS, and pytest code along with markdown drafts, while I created the files and executed all terminal setup, testing, and Git commands locally.
