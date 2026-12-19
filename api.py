from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from pipeline import ResearchStageError, Stage, StageEvent, run_research_pipeline


STAGES: tuple[Stage, ...] = ("search", "reader", "writer", "critic")


class ResearchRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=500)

    @field_validator("topic", mode="after")
    @classmethod
    def strip_topic(cls, topic: str) -> str:
        if not topic.strip():
            raise ValueError("Topic cannot be blank.")
        return topic.strip()


class ResearchAccepted(BaseModel):
    id: str


class StageState(BaseModel):
    stage: Stage
    status: Literal["pending", "running", "completed", "failed"] = "pending"


class RunError(BaseModel):
    stage: Stage | None
    message: str


class ResearchRun(BaseModel):
    id: str
    topic: str
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    stages: list[StageState] = Field(
        default_factory=lambda: [StageState(stage=stage) for stage in STAGES]
    )
    outputs: dict[Stage, str | None] = Field(
        default_factory=lambda: dict.fromkeys(STAGES)
    )
    error: RunError | None = None


def create_app() -> FastAPI:
    runs: dict[str, ResearchRun] = {}
    lock = Lock()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="research") as executor:
            application.state.executor = executor
            yield

    application = FastAPI(title="Deep Brief API", lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @application.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": "Provide a topic with 1 to 500 characters and non-blank text."},
        )

    def execute(run: ResearchRun) -> None:
        def update(event: StageEvent) -> None:
            # Record failure with the run error and terminal status in one update.
            if event.status == "failed":
                return
            with lock:
                stage = run.stages[STAGES.index(event.stage)]
                stage.status = event.status
                if event.status == "completed":
                    run.outputs[event.stage] = event.output

        with lock:
            run.status = "running"
        try:
            run_research_pipeline(run.topic, on_progress=update)
        except Exception as exc:
            with lock:
                failed_stage = exc.stage if isinstance(exc, ResearchStageError) else next(
                    (stage.stage for stage in run.stages if stage.status == "running"), None
                )
                if failed_stage is not None:
                    run.stages[STAGES.index(failed_stage)].status = "failed"
                run.error = RunError(
                    stage=failed_stage,
                    message=f"The {failed_stage} stage failed." if failed_stage else "Research failed.",
                )
                run.status = "failed"
        else:
            with lock:
                run.status = "completed"

    @application.post("/api/research", status_code=202)
    async def start_run(payload: ResearchRequest, request: Request) -> ResearchAccepted:
        run = ResearchRun(id=str(uuid4()), topic=payload.topic)
        with lock:
            runs[run.id] = run
        request.app.state.executor.submit(execute, run)
        return ResearchAccepted(id=run.id)

    @application.get("/api/research/{id}")
    async def get_run(id: str) -> ResearchRun:
        with lock:
            run = runs.get(id)
            if run is None:
                raise HTTPException(status_code=404, detail="Research run not found.")
            return run.model_copy(deep=True)

    frontend_dist = Path(__file__).resolve().parent / "frontend" / "dist"
    if (frontend_dist / "index.html").is_file():
        application.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

    return application


app = create_app()
