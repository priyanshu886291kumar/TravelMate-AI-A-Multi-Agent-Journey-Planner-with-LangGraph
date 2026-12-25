# ✈️ TravelMate AI — A Multi-Agent Journey Planner with LangGraph

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Render-46E3B7.svg?style=flat&logo=render)](https://travelmate-ai-o55f.onrender.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?style=flat&logo=fastapi)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-FF6F00.svg?style=flat)](https://github.com/langchain-ai/langgraph)
[![Groq](https://img.shields.io/badge/LLM-Groq-F55036.svg?style=flat)](https://groq.com/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791.svg?style=flat&logo=postgresql)](https://www.postgresql.org/)

🌐 **Live App:** [https://travelmate-ai-o55f.onrender.com/](https://travelmate-ai-o55f.onrender.com/)  
📖 **API Docs:** [https://travelmate-ai-o55f.onrender.com/docs](https://travelmate-ai-o55f.onrender.com/docs)

An autonomous AI travel planner that turns natural-language journey requests into comprehensive, day-by-day travel itineraries with live flight suggestions and curated hotel recommendations. Built using a multi-agent orchestration architecture powered by **LangGraph**, **Groq (`openai/gpt-oss-120b`)**, and **FastAPI**.

## Why TravelMate AI?

Planning a trip typically requires toggling between flight aggregators, hotel finders, travel blogs, and spreadsheets. TravelMate AI automates this workflow through specialized agents:

- ✈️ **Flight Search Agent**: Retrieves real-time routes, airlines, and terminal schedules via AviationStack.
- 🏨 **Hotel Research Agent**: Curates verified accommodations and stays using Tavily Web Search.
- 📝 **Itinerary Agent**: Crafts day-by-day itineraries tailored to budget and pacing constraints.
- 🔄 **Evaluator Agent**: Inspects draft itineraries in a self-correcting reflection loop.
- 🎯 **Synthesizer Agent**: Compiles the final executive markdown travel summary.

## Features

- ✈️ Flight research using AviationStack
- 🏨 Hotel suggestions using Tavily search
- 🧠 Multi-agent orchestration with LangGraph
- 📝 Structured travel itinerary generation
- 🌐 FastAPI backend with a simple web interface
- 💾 Conversation state persistence using PostgreSQL
- ⚡ LLM-powered responses with Groq

## Tech Stack

- Python 3.10+
- FastAPI
- Jinja2 + HTML/CSS/JavaScript frontend
- LangGraph
- LangChain
- Groq LLMs
- PostgreSQL
- Tavily API
- AviationStack API

## Project Structure

```text
.
├── app.py                # FastAPI app entry point
├── backend.py            # LangGraph travel workflow
├── requirements.txt      # Python dependencies
├── static/               # Static frontend assets
├── templates/            # HTML templates
└── tools/                # Flight and web search integrations
```

## Prerequisites

Before running the project locally, make sure you have:

- Python 3.10 or newer installed
- PostgreSQL running and accessible
- API keys for:
  - Groq
  - Tavily
  - AviationStack

## Environment Variables

Create a .env file in the project root with the following variables:

```env
DATABASE_URL=postgresql://user:password@localhost:5432/travel_db
GROQ_API_KEY=your_groq_api_key
AVIATIONSTACK_API_KEY=your_aviationstack_api_key
TAVILY_API_KEY=your_tavily_api_key
DEFAULT_ORIGIN_IATA=DAC
```

## Installation

```bash
python -m venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Running the App

Start the FastAPI server:

```bash
python app.py
```

Then open your browser at:

```text
http://127.0.0.1:8000/
```

## API Endpoints

- `GET /health` - Service health status & active feature capabilities
- `POST /api/travel` - Submit travel planning requests (`require_human_approval: true/false`)
- `POST /api/travel/resume` - Resume paused Human-in-the-Loop workflows

Example request:

```bash
curl -X POST http://127.0.0.1:8000/api/travel \
  -H "Content-Type: application/json" \
  -d '{"message":"Plan a 3-day trip to Tokyo with a budget of $1200"}'
```

## LangGraph Multi-Agent Workflow

```text
               [START]
                  │
      ┌───────────┴───────────┐
(Needs flights?)         (Local / Road Trip)
      ▼                       ▼
[flight_agent]          [hotel_agent]
      │                       │
      └───────────┬───────────┘
                  │
                  ▼
       [itinerary_agent] ◄────────┐ (Reflection Loop)
                  │               │
                  ▼               │
       [itinerary_reviewer] ──────┘ (If quality check fails)
                  │ (Passed)
                  ▼
            [final_agent]
                  │
                [END]
```

## Running with Docker Compose

To launch the web application along with PostgreSQL in one command:

```bash
docker-compose up --build
```

## Author

Crafted by **Priyanshu Kumar**  
- GitHub: [@priyanshu886291kumar](https://github.com/priyanshu886291kumar)
3. Make your changes
4. Open a pull request

## Acknowledgments

This project is built with the help of modern LLM tooling and travel APIs, and it is intended as a practical example of combining LangGraph agents with real-world applications.
