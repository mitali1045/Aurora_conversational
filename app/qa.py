# app/qa.py
import os, re
from typing import Any, Dict, List, Optional, Tuple
from rapidfuzz import fuzz
from typing import Set


GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

STOPWORDS = {
    "the","a","an","to","for","and","or","is","of","on","in","at","it","i","you","we","they",
    "he","she","them","him","her","are","was","were","be","been","am","will","would","could","should"
}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip().lower()

def _all_text_fields(m: Dict[str, Any]) -> str:
    # Concatenate common textual fields; ignore huge non-strings
    return " ".join(
        str(v) for v in m.values()
        if isinstance(v, (str, int, float))
    )

def _tokenize(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", _norm(s)) if w not in STOPWORDS}

def _candidate_snippets(question: str, messages: List[Dict[str,Any]], k: int = 5) -> List[str]:
    """
    Rank short sentences from messages by overlap + fuzzy similarity.
    Keeps things lightweight and avoids vector DBs.
    """
    q_toks = _tokenize(question)
    scored = []
    for m in messages:
        txt = _all_text_fields(m)
        # split into sentences to avoid dumping long blobs to the LLM
        for sent in re.split(r"[.!?]\s+", txt):
            s = sent.strip()
            if not s:
                continue
            s_norm = _norm(s)
            toks = set(re.findall(r"[a-z0-9]+", s_norm))
            overlap = len(q_toks & toks)
            fuzz_score = fuzz.WRatio(question, s)
            # small weighted score; tune conservatively
            score = overlap * 2 + (fuzz_score / 40.0)
            if score > 1.5:  # filter out very weak matches
                scored.append((score, s))
    scored.sort(key=lambda x: x[0], reverse=True)

    # dedupe while preserving order
    out, seen = [], set()
    for _, s in scored:
        key = s.lower()
        if key not in seen:
            seen.add(key)
            out.append(s)
        if len(out) >= k:
            break
    return out

def _generic_llm_answer(question: str, messages: List[Dict[str,Any]]) -> Optional[str]:
    """
    Simple grounded LLM answer:
    - uses top-K snippets
    - forces LLM to say 'I don't know' if unsure
    - light guardrail: must overlap vocab with snippets
    """
    if not GOOGLE_API_KEY:
        return None

    snippets = _candidate_snippets(question, messages, k=5)
    if not snippets:
        return None

    try:
        import google.generativeai as genai
        genai.configure(api_key=GOOGLE_API_KEY)

        numbered = [f"[{i+1}] {s}" for i, s in enumerate(snippets)]

        system = (
            "You are a careful assistant that ONLY uses the given snippets as evidence.\n"
            "Answer the question in ONE short sentence.\n"
            "If the snippets do not contain enough information to answer, reply exactly:\n"
            "\"I don't know from the snippets.\"\n"
            "Do NOT use any outside knowledge."
        )

        prompt = (
            system + "\n\nSNIPPETS:\n" + "\n".join(numbered) +
            f"\n\nQUESTION: {question}\nANSWER:"
        )

        model = genai.GenerativeModel(GEMINI_MODEL)
        resp = model.generate_content(
            prompt,
            generation_config={"temperature": 0}
        )
        ans = (getattr(resp, "text", "") or "").strip()
        print("LLM raw answer:", ans)  # debug

        if not ans:
            return None

        # If model explicitly says it doesn't know, treat as unknown
        if ans.lower().startswith("i don't know"):
            return None

        # Light grounding guardrail: answer must share vocab with snippets
        snippet_vocab = _tokenize(" ".join(snippets))
        if not any(tok in _norm(ans) for tok in list(snippet_vocab)[:30]):
            print("Guardrail: rejecting answer due to low token overlap")
            return None

        return ans
    except Exception as e:
        print("LLM error:", e)
        return None



def answer_question(question: str, messages: List[Dict[str, Any]]) -> Tuple[str, str]:
    """
    Generalized LLM path:
    - Try grounded LLM using top-K snippets.
    - If it can't answer, respond with a safe generic message.
    """
    # 1) Try grounded LLM
    ans = _generic_llm_answer(question, messages)
    if ans:
        return ans,"llm"

    # 2) Generic fallback (no overconfident guesses about members)
    return "This information isn’t available in the messages provided.", "unknown"


# --- debug helper -------
def top_snippets_for(question: str, messages: list[dict], k: int = 5) -> list[str]:
    return _candidate_snippets(question, messages, k=k)
