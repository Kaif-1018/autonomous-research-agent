from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

Stage = Literal["search", "reader", "writer", "critic"]


@dataclass(frozen=True)
class StageEvent:
    stage: Stage
    status: Literal["running", "completed", "failed"]
    output: str | None = None


class ResearchStageError(RuntimeError):
    def __init__(self, stage: Stage):
        self.stage = stage
        super().__init__(f"The {stage} stage failed.")


def _search(topic: str) -> str:
    from agents import build_search_agent

    result = build_search_agent().invoke({
        "messages": [("user", f"Find recent, reliable and detailed information about: {topic}")]
    })
    return result["messages"][-1].content


def _read(topic: str, search_results: str) -> str:
    from agents import build_reader_agent

    result = build_reader_agent().invoke({
        "messages": [("user",
            f"Based on the following search results about '{topic}', "
            f"pick the most relevant URL and scrape it for deeper content.\n\n"
            f"Search Results:\n{search_results[:800]}"
        )]
    })
    return result["messages"][-1].content


def _write(topic: str, search_results: str, scraped_content: str) -> str:
    from agents import writer_chain

    research = (
        f"SEARCH RESULTS:\n{search_results}\n\n"
        f"DETAILED SCRAPED CONTENT:\n{scraped_content}"
    )
    return writer_chain.invoke({"topic": topic, "research": research})


def _critique(report: str) -> str:
    from agents import critic_chain

    return critic_chain.invoke({"report": report})


def run_research_pipeline(
    topic: str, *, on_progress: Callable[[StageEvent], None] | None = None
) -> dict[str, str]:
    """Run the four research stages and optionally emit progress as they execute."""
    def run_stage(stage: Stage, operation: Callable[[], str]) -> str:
        if on_progress is not None:
            on_progress(StageEvent(stage, "running"))
        try:
            output = operation()
        except Exception as exc:
            if on_progress is not None:
                on_progress(StageEvent(stage, "failed"))
            raise ResearchStageError(stage) from exc
        if on_progress is not None:
            on_progress(StageEvent(stage, "completed", output))
        return output

    search_results = run_stage("search", lambda: _search(topic))
    scraped_content = run_stage("reader", lambda: _read(topic, search_results))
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

