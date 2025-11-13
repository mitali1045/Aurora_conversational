# Aurora QA – Member Messages QA Service

Welcome to Aurora QA! This service lets you ask natural-language questions about members, using only the data from the assignment’s `/messages` endpoint.

---

## What Can You Ask?

Here are some example questions you can try:

- “When is Layla planning her trip?”
- “How many cars does Vikram have?”
- “What are Amira’s favorite restaurants?”

---

## How Does It Work?

**1. Data Source**

- All answers come only from the external `/messages` endpoint provided in the assignment.

**2. Approach: Retrieval + LLM**

- **Fetching Messages:**  
  The service fetches messages from the endpoint and caches them briefly to avoid repeated calls.

- **Finding Relevant Snippets:**  
  It breaks messages into sentences and scores them against your question using:
  - Token overlap (ignoring common words)
  - Fuzzy matching (using rapidfuzz)
  - The top 5 most relevant sentences are selected.

- **LLM Reasoning:**  
  The system sends your question and the top snippets to a Gemini model, with a strict prompt:
  > “Use only these snippets as evidence; if they’re insufficient, say you don’t know.”
  - The model is set to be deterministic.
  - If the answer isn’t clearly supported by the snippets, it’s discarded.

- **Fallback:**  
  If there’s not enough info, you’ll get:
  > “This information isn’t available in the messages provided.”

---

## API Endpoints

All endpoints are defined in `app/main.py`.

### `GET /ask`

- **Purpose:** Main endpoint for asking questions.
- **Query Parameter:**  
  `question` (required) – your natural-language question.
- **Response:**  
  `{ "answer": "..." }`  
  or  
  `{ "answer": "This information isn’t available in the messages provided." }`

### `GET /healthz`

- **Purpose:** Health check.
- **Response:**  
  - `{"status": "ok", "messages": "reachable"}` if all is well.
  - `{"status": "degraded", "error": "..."}` if there’s a problem.

### `GET /debug/snippets`

- **Purpose:** See which snippets the LLM is using as evidence.
- **Query Parameters:**  
  - `question` (required)
  - `k` (optional, default 5) – number of snippets to return.
- **Response:**  
  ```json
  {
    "snippets": [
      "...",
      "..."
    ]
  }
  ```

---

## Configuration

The service is configured via environment variables:

- `MESSAGES_URL` – URL of the assignment’s `/messages` endpoint
- `GOOGLE_API_KEY` – Gemini API key (used by google-generativeai)
- `MESSAGES_TTL_SECONDS` (optional) – cache TTL for `/messages` (default small value)

---

## Running Locally

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1

python -m pip install -U pip
pip install -r requirements.txt

export MESSAGES_URL="https://<host>/messages/"
export GOOGLE_API_KEY="your-gemini-key"

python -m uvicorn app.main:app --reload --port 8000
```

Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)

Example:

`GET /ask?question=When%20is%20Layla%20planning%20her%20trip%3F`

---

## Notes on Alternatives

In the design, I briefly considered:

- **Pure rule-based extraction** (car counts, trip dates, restaurants):  
  Deterministic but brittle and hard to generalize to new question types.

- **Embedding + vector search:**  
  Stronger semantic retrieval but extra infra overhead for this small dataset.

The final solution uses retrieval + an LLM as a reasoning engine, constrained to the messages via top-K snippets and guardrails, which gives good coverage of natural-language questions while staying faithful to the `/messages` data.