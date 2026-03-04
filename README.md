# LangGraph First Graph (Email Triage)

This project builds the "first graph" email triage app from the LangGraph tutorial.

## Project layout

- `src/langgraph_first_graph/app.py` – main graph definition and CLI entrypoint
- `src/langgraph_first_graph/mock_responses.json` – default mock rules
- `pyproject.toml` – packaging and dependencies

## Setup

1. Create and activate a virtual environment (optional but recommended).
2. Install dependencies:
   ```powershell
   pip install -e .
   ```
3. Set your API key:
   ```powershell
   $env:OPENAI_API_KEY="your-key-here"
   ```

## Run

```powershell
langgraph-first-graph
```

The script runs two example emails (legitimate and spam) and prints the flow.

## Output examples

Mock mode run (trimmed):

```text
Processing legitimate email...
Alfred is processing an email from john.smith@example.com with subject: Question about your services

==================================================
Sir, you've received an email from john.smith@example.com.
Subject: Question about your services
Category: inquiry

I've prepared a draft response for your review:
--------------------------------------------------
Legitimate. Category: inquiry.
==================================================

Processing spam email...
Alfred is processing an email from winner@lottery-intl.com with subject: YOU HAVE WON $5,000,000!!!
Alfred has marked the email as spam. Reason: lottery scam requesting money and bank details.
The email has been moved to the spam folder.
```

## Run without install (optional)

If editable install is blocked by permissions, run via `PYTHONPATH`:

```powershell
$env:PYTHONPATH="C:\langgraph_first_graph\src"
python -m langgraph_first_graph
```

## Mock mode (no API)

You can run without API calls using a JSON rules file:

```powershell
$env:USE_MOCK_LLM="1"
langgraph-first-graph
```

Default rules live in `C:\langgraph_first_graph\src\langgraph_first_graph\mock_responses.json`.
To point at a custom file:

```powershell
$env:USE_MOCK_LLM="1"
$env:MOCK_RESPONSES_PATH="C:\path\to\your_mock_responses.json"
langgraph-first-graph
```

### Mock rules format

`mock_responses.json` is a list of rules. Each rule has:
- `contains`: list of substrings to look for in the prompt
- `response`: the model response to return

Example:
```json
[
  {
    "contains": ["lottery", "prize", "bank details"],
    "response": "Spam. Reason: lottery scam requesting money and bank details."
  }
]
```

## Configuration

- `OPENAI_API_KEY`: required for real API calls
- `USE_MOCK_LLM=1`: enable mock mode
- `MOCK_RESPONSES_PATH`: path to a custom mock JSON file

### Environment template

Use the provided template to avoid committing secrets:

```powershell
Copy-Item .env.example .env
```

## Troubleshooting

- **OpenAI quota error**: `insufficient_quota` means the API key has no credits. Add billing or use a key with quota.
- **Pip permissions on Windows**: use `pip install --user -e .` or run via `PYTHONPATH` as shown above.
- **Python 3.14 warning**: LangChain Core emits a Pydantic v1 compatibility warning; it’s safe to ignore for this demo.

## GitHub upload (no secrets)

```powershell
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin <your-repo-url>
git push -u origin main
```

Make sure `.env` stays untracked (it’s in `.gitignore`) and never paste API keys into commits.
