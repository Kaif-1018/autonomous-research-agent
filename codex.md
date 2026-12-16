# React frontend migration

React is now the web interface. FastAPI exposes progress from the same four-stage workflow used by the CLI.

## Backend contracts

- `POST /api/research` accepts `{ "topic": "..." }` and returns `202` with `{ "id": "..." }`. Reject blank topics and topics longer than 500 characters.
- `GET /api/research/{id}` returns `{ id, topic, status, stages, outputs, error }`. Status is `queued`, `running`, `completed`, or `failed`. Stages are an ordered array of `{ stage, status }` for `search`, `reader`, `writer`, and `critic`. Each stage is `pending`, `running`, `completed`, or `failed`. Outputs are keyed by stage and contain strings or null when unavailable. Error is null or `{ stage, message }`. Its stage may be null if the failure cannot be attributed to one stage. Unknown IDs return 404.
- Poll every 2 seconds while queued or running. Stop on completion, failure, or unmount.
- Store runs in memory for local development. State is lost on restart and is not shared between processes.

## Files to create or modify

- `pipeline.py`: shared orchestration, progress callback, and CLI entry point.
- `agents.py`, `tools.py`: reuse existing agents and tools; change only as needed.
- `api.py` and backend tests: API, run state, validation, and error handling.
- `requirements.txt`: API and test dependencies.
- `frontend/`: React, TypeScript, Vite configuration, components, hooks, API client, and tests.
- `README.md`: setup, commands, API behavior, and limitations.

## Phase 1: Shared pipeline

1. Extract the sequence duplicated in `app.py` and `pipeline.py` into one callable function. Preserve the search, reader, writer, and critic prompts and outputs.
2. Provide a callback reporting stage start, completion with output, and failure. Keep `run_research_pipeline(topic)` or a compatible CLI wrapper.
3. Keep the pipeline independent of the HTTP framework. Identify the failed stage instead of reporting success after an error.

**Done when:** The CLI still runs and a mocked invocation emits all stages in order, including intermediate outputs and failure information.

## Phase 2: Backend API

1. Implement the proposed endpoints using FastAPI and a background executor. Generate unique run IDs and protect shared state against concurrent access.
2. Validate topics before starting work. Return safe errors and preserve outputs from completed stages after a failure.
3. Read API keys from the server environment. Configure CORS for the local frontend origin and document development ports and startup commands.
4. Add mocked tests for validation, unknown IDs, stage transitions, completion, and failures without paid API calls.

**Done when:** A client can submit a topic and observe completion or a clear stage failure.

## Phase 3: React interface

1. Create the app with strict TypeScript. Provide an accessible topic form, validation, submit button, and example topics that populate the input.
2. Display stages in order with text labels for pending, running, completed, and failed states. Poll the API and clean up timers when a run ends or the component unmounts.
3. Show expandable search and reader output, a Markdown report, a Markdown download, and critic feedback. Show partial results and the failed stage on failure.
4. Provide loading, network-error, retry, and new-run states. Disable duplicate submissions while starting a run. Support keyboard access and mobile and desktop layouts.
5. Use the existing dark and orange visual direction unless a new design is specified. Render external content safely without executing raw HTML.

**Done when:** A user can complete a run, inspect outputs, and download the report through React.

## Phase 4: Verification and transition

1. Test the React flow with mocked API responses: validation, progress, completion, failure, retry, download, and polling cleanup.
2. Run backend tests and the frontend production build. Check desktop and mobile layouts.
3. When credentials are available, run one real end-to-end request and inspect the report and source links. Record any unverified checks if credentials are unavailable.
4. Update the README with prerequisites, environment variables, frontend and backend commands, CLI usage, and in-memory job limitations. Retire Streamlit only after verification.

**Done when:** The documented setup works, tests and build pass, and real integration is checked or its absence explicitly recorded.

**Verification:** The production build, 10 backend tests, and seven Playwright tests passed. The production frontend also completed a run through the Vite proxy and FastAPI with stubbed provider calls. The live OpenAI and Tavily run was skipped because neither credential was configured. Streamlit was retired after these checks.

## Constraints

- Never expose OpenAI or Tavily keys in frontend code, responses, or logs. Do not commit `.env` files.
- Preserve research behavior and CLI support. Do not claim the critic independently verifies sources: it only receives the report.
- Keep API contracts and TypeScript types aligned. Treat server stage order as authoritative and stop polling after a terminal state.
- Do not introduce authentication, a database, deployment infrastructure, or a queue service in this migration. Decide on these separately for public or multi-user deployment.
- Do not remove the old UI until the replacement has passed verification.
