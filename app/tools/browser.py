"""Browser tools: open pages, search the web (with a spoken answer), and answer questions from the web."""
from __future__ import annotations
from pydantic import BaseModel, Field
from app.browser.controller import BrowserController
from app.browser.search import WebSearchProvider

browser = BrowserController()
searcher = WebSearchProvider()

class OpenUrlArgs(BaseModel):
    url: str

class SearchWebArgs(BaseModel):
    query: str
    engine: str = "google"
    open_browser: bool = Field(default=True, description="Also open the results in the browser")

class WebAnswerArgs(BaseModel):
    question: str = Field(description="A factual question to answer from the web, e.g. 'who won the 2022 World Cup'")

class SearchYouTubeArgs(BaseModel):
    query: str

SYSTEM = ("You are KAZ, answering TMB by voice. Use ONLY the search results given. Reply in 2 or 3 short spoken sentences, "
          "no emojis, no markdown, no URLs. If the results don't contain the answer, say you couldn't find it. "
          "Never invent facts, numbers, or dates.")

async def _answer_from_web(question: str) -> tuple[bool, str]:
    # 1. Gemini with Google Search grounding (needs a billed Google key; skipped automatically otherwise)
    try:
        from app.ai.router import get_router
        grounded = await get_router().grounded_answer(question)
        if grounded:
            return True, grounded
    except Exception:
        pass
    # 2. Web search results (Brave) read and summarised by the research tier (Gemini first)
    results = await searcher.search(question, num=5)
    wiki = ""
    if len(results) < 2 or any(w in question.lower() for w in ("who is", "who was", "what is", "what are", "define", "history of")):
        wiki = await searcher.wikipedia_summary(question)
    if not results and not wiki:
        return False, "I couldn't reach the web search right now."

    lines = [f"- {r['title']}: {r['snippet']}" for r in results if r["snippet"]]
    context = "\n".join(lines[:5])
    if wiki:
        context = f"Wikipedia: {wiki}\n" + context
    try:
        from app.ai.router import get_router
        resp = await get_router().generate_fast(f"Question: {question}\n\nSearch results:\n{context}", system=SYSTEM, max_tokens=300, tier="research")
        if resp.text:
            return True, resp.text.strip()
    except Exception:
        pass
    first = results[0] if results else None
    return True, (f"{first['title']}. {first['snippet']}" if first and first["snippet"] else wiki[:300])

async def open_url(args: OpenUrlArgs):
    return await browser.open(args.url)

async def search_web(args: SearchWebArgs):
    """Open the search in the browser (visual) and speak a short summary of what it found."""
    if args.open_browser:
        await browser.search(args.query, engine=args.engine)
    ok, text = await _answer_from_web(args.query)
    return {"ok": ok, "result": text if ok else f"I opened the search for {args.query}, but {text[0].lower() + text[1:]}"}

async def web_answer(args: WebAnswerArgs):
    """Answer a factual question from the web without opening a browser."""
    ok, text = await _answer_from_web(args.question)
    return {"ok": ok, "result": text}

async def search_youtube(args: SearchYouTubeArgs):
    return await browser.search(args.query, engine="youtube")

async def open_browser(args: OpenUrlArgs | None = None):
    url = args.url if args else None
    return await browser.open(url)
