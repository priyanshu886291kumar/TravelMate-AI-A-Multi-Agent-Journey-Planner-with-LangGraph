from pathlib import Path
import traceback
import uvicorn

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from backend import run_travel_agent, resume_travel_agent

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="TripMate AI",
    description="LangGraph Multi-Agent Travel Planner with Conditional Routing, Loops, and Human-in-the-Loop",
    version="1.1.0"
)


app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static"
)


templates = Jinja2Templates(
    directory=str(BASE_DIR / "templates")
)



class TravelRequest(BaseModel):
    message: str
    thread_id: str | None = None
    require_human_approval: bool = False


class TravelResumeRequest(BaseModel):
    thread_id: str
    approved: bool = True
    feedback: str = ""



@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


@app.post("/api/travel")
async def travel_planner(request_data: TravelRequest):
    try:
        user_message = request_data.message.strip()

        if not user_message:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "Message cannot be empty."
                }
            )

        result = run_travel_agent(
            user_input=user_message,
            thread_id=request_data.thread_id,
            require_human_approval=request_data.require_human_approval
        )

        return JSONResponse(
            content={
                "success": True,
                "status": result.get("status", "completed"),
                "thread_id": result["thread_id"],
                "answer": result.get("answer", ""),
                "flight_results": result.get("flight_results", ""),
                "hotel_results": result.get("hotel_results", ""),
                "itinerary": result.get("itinerary", ""),
                "next_node": result.get("next_node", []),
                "message": result.get("message", ""),
                "llm_calls": result.get("llm_calls", 0),
            }
        )

    except Exception as e:
        print("ERROR:", e)
        traceback.print_exc()

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e)
            }
        )


@app.post("/api/travel/resume")
async def travel_resume(request_data: TravelResumeRequest):
    try:
        if not request_data.thread_id:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "thread_id is required to resume execution."
                }
            )

        result = resume_travel_agent(
            thread_id=request_data.thread_id,
            approved=request_data.approved,
            human_feedback=request_data.feedback
        )

        return JSONResponse(
            content={
                "success": True,
                "status": result.get("status", "completed"),
                "thread_id": result["thread_id"],
                "answer": result.get("answer", ""),
                "flight_results": result.get("flight_results", ""),
                "hotel_results": result.get("hotel_results", ""),
                "itinerary": result.get("itinerary", ""),
                "next_node": result.get("next_node", []),
                "message": result.get("message", ""),
                "llm_calls": result.get("llm_calls", 0),
            }
        )

    except Exception as e:
        print("ERROR:", e)
        traceback.print_exc()

        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e)
            }
        )



@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "TravelMate AI API",
        "version": "1.1.0",
        "features": {
            "conditional_routing": True,
            "evaluator_loop": True,
            "human_in_the_loop": True
        }
    }


@app.get("/favicon.ico")
async def favicon():
    return JSONResponse(content={})



if __name__ == "__main__":
    import os
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=port,
        reload=False
    )