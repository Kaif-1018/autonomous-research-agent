# Deep Brief · Autonomous Multi-Agent Research Platform

Deep Brief turns a topic into a cited research report and critique. The **React** interface shows progress and results from the **FastAPI** backend. The Python pipeline uses **LangChain**, **Groq (GPT-OSS 120B)**, and **Tavily Search**.

---

## 🛠 Features & Architecture

The system executes a 4-stage collaborative multi-agent pipeline designed to automate comprehensive web research and structured report generation:

1. **Search Agent** uses Tavily to gather web sources, snippets, and available page text on the requested topic.
2. **Read stage** selects a page excerpt from those results and falls back to a labeled search snippet when page text is unavailable.
3. **Writer Chain** turns the findings into a report with an introduction, key findings, conclusion, and sources.
4. **Critic Chain** scores the report and suggests improvements based on the report text. It does not independently verify claims against the sources.

---

## 🚀 Setup & Execution Guide

### 1. Prerequisites
- Python 3.10 or higher
- Node.js 22.12 or higher and npm for the React frontend
- **Groq API Key**: [Get a Groq key](https://console.groq.com/keys)
- **Tavily API Key**: [Get a free Tavily key](https://tavily.com)

### 2. Configure Environment Variables
Create a `.env` file in the project root using [.env.example](.env.example). Use your own keys for a live research run. Keep the file out of version control and any frontend configuration.
```env
GROQ_API_KEY=your_groq_api_key_here
TAVILY_API_KEY=your_tavily_api_key_here
```

### 3. Set Up Virtual Environment & Dependencies

Open PowerShell in the project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## 🖥 How to Run

### Option 1: React web interface

Start the Python API in one terminal from the project root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

In a second terminal, launch the frontend:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Enter a topic to start a run, follow the stages, and download the report as Markdown. Vite forwards API requests to port 8000.

To create and preview a production build, run `npm.cmd run build` and then `npm.cmd run preview` from `frontend`. Open [http://127.0.0.1:4173](http://127.0.0.1:4173) with FastAPI still running. For hosting outside Vite, serve the built files and forward same-origin `/api/` requests to FastAPI.

### Option 2: Command Line Interface (CLI)
Run the pipeline directly from your terminal:

```powershell
.\.venv\Scripts\python.exe pipeline.py
```
You will be prompted for a research topic, and the system will log each agent's execution progress directly in your console.

### Option 3: Local research API

With the API running, open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) to try the endpoints, or use PowerShell:

```powershell
$run = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/research -ContentType 'application/json' -Body '{"topic":"Solar energy storage"}'
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/research/$($run.id)"
```

The POST returns HTTP 202 and a run ID. A topic must contain non-blank text and can have at most 500 characters. Poll GET every two seconds until the run is `completed` or `failed`. The response includes ordered stage statuses, available outputs, and a safe error message on failure. Completed outputs remain available if a later stage fails.

Browser requests are allowed from `http://localhost:5173` and `http://127.0.0.1:5173` for local frontend development. The API has no authentication. Use one server process for local development because run history is stored in memory and is lost when the process restarts.

### Verify locally

The backend tests and browser tests use mocks and do not require credentials. Run the backend tests from the root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

In the frontend directory, install the browser once and run the Playwright suite and build:

```powershell
cd frontend
npm.cmd ci
npx.cmd playwright install chromium
npm.cmd test
npm.cmd run build
```

If Chrome is already installed, set `$env:DEEP_BRIEF_TEST_BROWSER='chrome'` before `npm.cmd test` to use it instead of installing Chromium. The suite starts its own Vite server on port 5190 and intercepts the research API.

To check the live integration, configure both provider keys, start the API and frontend, and submit a topic such as "Solar energy storage". Check that all four stages complete and inspect the report, its source links, and the Markdown download.
