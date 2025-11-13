Aurora QA – Member Messages QA Service

This service exposes a small HTTP API that can answer natural-language questions about members using only the data from the assignment’s /messages endpoint.

Example questions:

“When is Layla planning her trip?”

“How many cars does Vikram have?”

“What are Amira’s favorite restaurants?”

1. Design Overview

Source of truth

All answers are inferred only from the external GET /messages endpoint provided in the task.

Approach: retrieval + LLM

Fetch messages

fetch_messages() (app/client.py) calls MESSAGES_URL and caches the JSON response for a short TTL to avoid repeated upstream calls.

Select candidate snippets

_candidate_snippets() (app/qa.py) flattens messages to text, splits into sentences, and scores them against the question using:

token overlap (after stopword removal)

fuzzy similarity (rapidfuzz)

Returns the top-K (e.g. 5) most relevant sentences.

Grounded LLM reasoning

_generic_llm_answer() sends the question + top-K snippets + a strict prompt to a Gemini model:

“Use only these snippets as evidence; if they’re insufficient, say you don’t know.”

Temperature = 0 for deterministic behavior.

A simple token-overlap check between answer and snippets acts as a guardrail; off-topic answers are discarded.

Fallback

If the model can’t answer, answer_question() returns:

"This information isn’t available in the messages provided."


This gives a generalized solution (not hard-coded per member or question type) while still being grounded in the /messages data.

2. API Endpoints

All endpoints are defined in app/main.py.

GET /ask

Main endpoint for the assignment.

Query params

question – natural-language question (required)

Response

{ "answer": "..." }


If the system cannot infer the answer from the messages:

{ "answer": "This information isn’t available in the messages provided." }

GET /healthz

Simple health check:

Fetches /messages and returns:

{"status": "ok", "messages": "reachable"} on success, or

{"status": "degraded", "error": "..."} on failure.

GET /debug/snippets

Debug helper to see what the LLM is using as evidence.

Query params

question – natural-language question (required)

k – number of snippets (optional, default 5)

Response

{
  "snippets": [
    "…",
    "…"
  ]
}

3. Configuration

The service is configured via environment variables:

MESSAGES_URL – URL of the assignment’s /messages endpoint

GOOGLE_API_KEY – Gemini API key (used by google-generativeai)

GEMINI_MODEL (optional) – defaults to gemini-1.5-flash

MESSAGES_TTL_SECONDS (optional) – cache TTL for /messages (default small value)

4. Running Locally
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1

python -m pip install -U pip
pip install -r requirements.txt

export MESSAGES_URL="https://<host>/messages/"
export GOOGLE_API_KEY="your-gemini-key"

python -m uvicorn app.main:app --reload --port 8000


Swagger UI: http://localhost:8000/docs

Example:

GET /ask?question=When%20is%20Layla%20planning%20her%20trip%3F

5. Notes on Alternatives

In the design, I briefly considered:

Pure rule-based extraction (car counts, trip dates, restaurants)

Deterministic but brittle and hard to generalize to new question types.

Embedding + vector search

Stronger semantic retrieval but extra infra overhead for this small dataset.

The final solution uses retrieval + an LLM as a reasoning engine, constrained to the messages via top-K snippets and guardrails, which gives good coverage of natural-language questions while staying faithful to the /messages data.