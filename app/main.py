try:
    import importlib.metadata as _im
    if not hasattr(_im, "packages_distributions"):
        import importlib_metadata as _imm
        _im.packages_distributions = _imm.packages_distributions
except Exception:
    pass
from fastapi import FastAPI, Query, HTTPException
from pydantic import BaseModel
from typing import List
from app.client import fetch_messages
from app.qa import answer_question, top_snippets_for
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
load_dotenv()


app = FastAPI(title="Aurora QA", version="0.4.0")

class AskResponse(BaseModel):
    answer: str

class SnippetsResponse(BaseModel):
    snippets: List[str]

@app.get("/healthz")
def healthz():
    try:
        _ = fetch_messages()
        return {"status": "ok", "messages": "reachable"}
    except Exception as e:
        return {"status": "degraded", "error": str(e)}

@app.get("/ask", response_model=AskResponse)
def ask(question: str = Query(..., min_length=3, description="NL question")):
    try:
        messages = fetch_messages()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch messages: {e}")
    
    answer, source = answer_question(question, messages)  
    return AskResponse(answer=answer)


@app.get("/debug/snippets", response_model=SnippetsResponse)
def debug_snippets(
    question: str = Query(..., min_length=3),
    k: int = Query(5, ge=1, le=10)
):
    try:
        messages = fetch_messages()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch messages: {e}")
    return SnippetsResponse(snippets=top_snippets_for(question, messages, k))


@app.get("/debug/raw")
def debug_raw():
    import httpx, os
    url = os.getenv("MESSAGES_URL", "https://november7-730026606190.europe-west1.run.app/messages/")
    with httpx.Client(timeout=20.0, follow_redirects=True, headers={"Accept":"application/json"}) as c:
        r = c.get(url)
        return JSONResponse(content={"status": r.status_code, "headers": dict(r.headers), "body": r.json()})
