# ResearchMind · Autonomous Multi-Agent Research Platform

An autonomous, multi-agent AI research platform powered by **Python**, **LangChain**, **OpenAI (GPT-4o-mini)**, and **Tavily Search**.

---

## 🛠 Features & Architecture

The system executes a 4-stage collaborative multi-agent pipeline designed to automate comprehensive web research and structured report generation:

1. **Search Agent** ([agents.py](file:///agents.py)): Uses the Tavily Search API ([tools.py](file:///tools.py)) to gather recent, high-quality web sources and snippets on the requested topic.
2. **Reader Agent** ([agents.py](file:///agents.py)): Autonomously evaluates search findings, selects the most relevant source URLs, and extracts clean web content via BeautifulSoup.
3. **Writer Chain** ([agents.py](file:///agents.py)): Synthesizes gathered research into a comprehensive, structured report (Introduction, Key Findings, Conclusion, and Citations).
4. **Critic Chain** ([agents.py](file:///agents.py)): Performs automated evaluation ("LLM-as-a-Judge") by scoring the report against factual consistency and clarity criteria.

---

## 🚀 Setup & Execution Guide

### 1. Prerequisites
- Python 3.10 or higher
- **OpenAI API Key**: [Get an OpenAI key](https://platform.openai.com/api-keys)
- **Tavily API Key**: [Get a free Tavily key](https://tavily.com)

### 2. Configure Environment Variables
Create a `.env` file in the root directory (see [.env.example](file:///.env.example)):
```env
OPENAI_API_KEY=your_openai_api_key_here
TAVILY_API_KEY=your_tavily_api_key_here
```

### 3. Set Up Virtual Environment & Dependencies

Open PowerShell in the project directory:

```powershell
# Create virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\activate

# Install requirements
pip install -r requirements.txt
```

---

## 🖥 How to Run

### Option 1: Web Interface
Run the interactive dashboard:

```powershell
streamlit run app.py
```

### Option 2: Command Line Interface (CLI)
Run the pipeline directly from your terminal:

```powershell
python pipeline.py
```
You will be prompted for a research topic, and the system will log each agent's execution progress directly in your console.
