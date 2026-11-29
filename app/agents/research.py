"""Research agent."""
from __future__ import annotations
from pathlib import Path
from app.agents.base import Agent
from app.browser.search import WebSearchProvider
from app.tools.filesystem import create_file, CreateFileArgs

class ResearchAgent(Agent):
    def __init__(self, goal: str, output: str = "~/Documents/research.md"):
        super().__init__(goal)
        self.output = Path(output).expanduser()
        self.searcher = WebSearchProvider()

    async def run(self):
        # 1. search
        results = await self.searcher.search(self.goal)
        # 2. fetch first result
        text = ""
        if results:
            text = await self.searcher.open_and_extract(results[0]["url"])
        # 3. create doc
        content = f"# Research: {self.goal}\n\nSources: {results}\n\nExtract: {text[:5000]}"
        await create_file(CreateFileArgs(path=str(self.output), content=content))
        return {"ok": True, "output": str(self.output), "sources": results}
