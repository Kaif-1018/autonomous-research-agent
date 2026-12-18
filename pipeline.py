from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, TypeVar

Stage = Literal["search", "reader", "writer", "critic"]
T = TypeVar("T")


@dataclass(frozen=True)
class StageEvent:
    stage: Stage
    status: Literal["running", "completed", "failed"]
    output: str | None = None


class ResearchStageError(RuntimeError):
    def __init__(self, stage: Stage):
        self.stage = stage
        super().__init__(f"The {stage} stage failed.")


def _search(topic: str) -> tuple[str, list[dict[str, str]]]:
    from langchain_core.messages import ToolMessage

    from agents import build_search_agent

    result = build_search_agent().invoke({
        "messages": [("user", f"Use web_search to find recent, reliable and detailed information about: {topic}")]
    })
    messages = result["messages"]
    search_messages = [
        message for message in messages
        if isinstance(message, ToolMessage) and message.name == "web_search" and message.artifact
    ]
    if not search_messages:
        raise ValueError("Search returned no sources.")
    sources = [source for message in search_messages for source in message.artifact]
    summary = messages[-1].content or "\n".join(message.content for message in search_messages)
    return summary, sources


def _read(sources: list[dict[str, str]]) -> str:
    for field, label in (("page_text", "Page excerpt"), ("snippet", "Search snippet (page text unavailable)")):
        for source in sources:
            if source[field]:
                return f"{source['title']}\nURL: {source['url']}\n\n{label}:\n{source[field]}"
    raise ValueError("Search results contained no readable source text.")


def _write(topic: str, search_results: str, scraped_content: str) -> str:
    from agents import writer_chain

    research = (
        f"SEARCH RESULTS:\n{search_results}\n\n"
        f"SOURCE EVIDENCE:\n{scraped_content}"
    )
    return writer_chain.invoke({"topic": topic, "research": research})


def _critique(report: str) -> str:
    from agents import critic_chain

    return critic_chain.invoke({"report": report})


def run_research_pipeline(
    topic: str, *, on_progress: Callable[[StageEvent], None] | None = None
) -> dict[str, str]:
    """Run the four research stages and optionally emit progress as they execute."""
    def run_stage(stage: Stage, operation: Callable[[], T], display: Callable[[T], str] = str) -> T:
        if on_progress is not None:
            on_progress(StageEvent(stage, "running"))
        try:
            output = operation()
        except Exception as exc:
            if on_progress is not None:
                on_progress(StageEvent(stage, "failed"))
            raise ResearchStageError(stage) from exc
        if on_progress is not None:
            on_progress(StageEvent(stage, "completed", display(output)))
        return output

    search_results, sources = run_stage("search", lambda: _search(topic), lambda result: result[0])
    scraped_content = run_stage("reader", lambda: _read(sources))
    report = run_stage("writer", lambda: _write(topic, search_results, scraped_content))
    feedback = run_stage("critic", lambda: _critique(report))
    return {
        "search_results": search_results,
        "scraped_content": scraped_content,
        "report": report,
        "feedback": feedback,
    }


def main() -> int:
    import sys

    def print_progress(event: StageEvent) -> None:
        if event.status == "running":
            print(f"\n{event.stage.title()} is working...")
        elif event.status == "completed":
            print(event.output)

    topic = input("\nEnter a research topic: ")
    try:
        run_research_pipeline(topic, on_progress=print_progress)
    except ResearchStageError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

