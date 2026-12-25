import os 
import certifi
from dotenv import load_dotenv

load_dotenv()

os.environ["SSL_CERT_FILE"] = certifi.where()
os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()

from typing import TypedDict, Annotated
import operator
import uuid
import logging

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import (
    AnyMessage,
    HumanMessage,
    AIMessage,
    SystemMessage,
)
from langchain_groq import ChatGroq
from tools.tavily_tool import tavily_search
from tools.flight_tool import search_flights

logger = logging.getLogger(__name__)


# =========================
# LLM Configuration
# =========================

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

def get_llm():
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is missing. Please add it to your .env file.")
    return ChatGroq(
        model=GROQ_MODEL,
        api_key=GROQ_API_KEY,
        temperature=0.3
    )


# =========================================================================
# LangGraph Concept: Custom State Schema with Reducers
# =========================================================================

class TravelState(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    user_query: str
    trip_type: str                   # "flight_trip" or "local_or_hotel_only"
    flight_results: str
    hotel_results: str
    itinerary: str
    itinerary_review_count: int      # For Loop/Cycle tracking
    review_feedback: str             # Feedback for generator-evaluator loop
    human_approved: bool             # Human-in-the-Loop flag
    human_feedback: str              # User modifications during HITL pause
    llm_calls: int


# =========================================================================
# Agents / Graph Nodes
# =========================================================================

def flight_agent(state: TravelState):
    """Searches live flights using AviationStack API."""
    query = state["user_query"]
    if state.get("human_feedback") and not state.get("human_approved", True):
        query = f"{query} {state['human_feedback']}"
    flight_data = search_flights(query)

    return {
        "flight_results": flight_data,
        "messages": [
            AIMessage(content="Flight search completed.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


def hotel_agent(state: TravelState):
    """Finds top accommodations using Tavily Web Search."""
    query = f"Best hotels, stays and accommodations for {state['user_query']}"
    if state.get("human_feedback") and not state.get("human_approved", True):
        query = f"{query} ({state['human_feedback']})"
    hotel_results = tavily_search(query)

    return {
        "hotel_results": hotel_results,
        "messages": [
            AIMessage(content="Hotel and accommodation research completed.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


def human_review(state: TravelState):
    """
    [Concept C - Human-in-the-Loop Gate]:
    Checkpoint node after flight and hotel research.
    In HITL mode, execution pauses right before this node so the user can approve
    or reject the fetched flight/hotel options.
    """
    return {}


def itinerary_agent(state: TravelState):
    """
    Generates or iteratively refines the travel itinerary.
    If review_feedback or human_feedback is present, refines the plan (Looping behavior).
    """
    llm = get_llm()
    feedback = state.get("review_feedback", "")
    user_hitl_feedback = state.get("human_feedback", "")

    refinement_note = ""
    if feedback:
        refinement_note += f"\nReviewer Feedback to Address:\n{feedback}\n"
    if user_hitl_feedback:
        refinement_note += f"\nUser Preferences/Modifications:\n{user_hitl_feedback}\n"

    prompt = f"""
Create a complete, realistic day-by-day travel itinerary.

User Query:
{state['user_query']}

Flight Information:
{state.get('flight_results', 'No flights requested or applicable.')}

Hotel Options:
{state.get('hotel_results', 'No hotels found.')}
{refinement_note}
Make the itinerary practical, detailed (morning, afternoon, evening activities), budget-aware, and easy to follow.
Include realistic estimated costs, currency tips, and recommended local transit (train, metro, cab) between spots.
"""

    response = llm.invoke([
        SystemMessage(content="You are an expert travel planner creating actionable day-by-day schedules."),
        HumanMessage(content=prompt)
    ])

    return {
        "itinerary": response.content,
        "messages": [response],
        "review_feedback": "",  # Clear feedback after applying
        "llm_calls": state.get("llm_calls", 0) + 1
    }


def itinerary_reviewer(state: TravelState):
    """
    LangGraph Concept: Evaluator / Reflection Node (Part B: Loop).
    Validates whether the itinerary is comprehensive, contains day-wise breakdowns,
    and has clear recommendations. If incomplete, it sends feedback to loop back.
    """
    itinerary_text = state.get("itinerary", "")
    review_count = state.get("itinerary_review_count", 0)

    # Simple heuristic + LLM reflection check
    has_enough_detail = len(itinerary_text.split()) > 150
    has_schedule = any(kw in itinerary_text.lower() for kw in ["day 1", "day 2", "morning", "afternoon"])

    if (not has_enough_detail or not has_schedule) and review_count < 1:
        feedback = "The itinerary is too brief. Please expand into clear Morning, Afternoon, and Evening activities with estimated transit times."
        return {
            "review_feedback": feedback,
            "itinerary_review_count": review_count + 1,
            "messages": [AIMessage(content=f"Evaluator: Itinerary needs expansion. Looping back for revision.")]
        }

    return {
        "review_feedback": "",
        "itinerary_review_count": review_count + 1,
        "messages": [AIMessage(content="Evaluator: Itinerary quality check passed.")]
    }


def final_agent(state: TravelState):
    """Synthesizes all outputs into a polished final Markdown travel guide."""
    llm = get_llm()

    final_prompt = f"""
Generate the final, beautifully formatted travel plan for the user.

User Request:
{state['user_query']}

Trip Type:
{state.get('trip_type', 'flight_trip')}

Flights:
{state.get('flight_results', 'N/A (Local / Road Trip / No flights requested)')}

Hotels:
{state.get('hotel_results', 'N/A')}

Itinerary:
{state.get('itinerary', 'N/A')}

Human Customization / Approval:
{state.get('human_feedback', 'Direct autonomous generation')}

Format the final response cleanly in Markdown using these sections:
1. Trip Summary
2. Flight & Transit Information
3. Accommodation Suggestions
4. Day-by-Day Detailed Itinerary
5. Estimated Budget Breakdown
6. Travel Tips & Final Recommendations
"""

    response = llm.invoke([
        SystemMessage(content="You are a professional AI travel booking assistant."),
        HumanMessage(content=final_prompt)
    ])

    return {
        "messages": [response],
        "llm_calls": state.get("llm_calls", 0) + 1
    }


# =========================================================================
# LangGraph Concept: Conditional Edges & Routing Functions (Part A & B)
# =========================================================================

def route_trip_type(state: TravelState) -> str:
    """
    [Concept A - Conditional Routing]:
    Determines if user query requires flight search or if it's local / hotel only.
    """
    q = state["user_query"].lower()
    local_keywords = [
        "road trip", "staycation", "local trip", "no flight", "without flight",
        "only hotel", "hotels only", "drive to", "rental car", "local sightseeing"
    ]
    if any(keyword in q for keyword in local_keywords):
        return "hotel_agent"
    return "flight_agent"


def route_human_approval(state: TravelState) -> str:
    """
    [Concept C - HITL Feedback Router]:
    If human_approved is True, proceeds to itinerary_agent.
    If human_approved is False, loops back to flight_agent or hotel_agent
    to re-fetch results based on human_feedback.
    """
    if state.get("human_approved", True):
        return "itinerary_agent"

    feedback = state.get("human_feedback", "").lower()
    flight_keywords = ["flight", "flights", "airport", "airline", "fly", "from "]
    if any(kw in feedback for kw in flight_keywords) and state.get("trip_type") != "local_or_hotel_only":
        return "flight_agent"

    return "hotel_agent"


def check_itinerary_review(state: TravelState) -> str:
    """
    [Concept B - Loop / Cycle]:
    Evaluator-Optimizer loop. If review_feedback exists and max retries not exceeded,
    loops back to itinerary_agent; otherwise proceeds to final_agent.
    """
    if state.get("review_feedback") and state.get("itinerary_review_count", 0) <= 1:
        return "itinerary_agent"   # Cycle / Loop back
    return "final_agent"           # Proceed forward


# =========================================================================
# Build Graph Structure
# =========================================================================

def create_travel_graph():
    builder = StateGraph(TravelState)

    # 1. Register Nodes
    builder.add_node("flight_agent", flight_agent)
    builder.add_node("hotel_agent", hotel_agent)
    builder.add_node("human_review", human_review)
    builder.add_node("itinerary_agent", itinerary_agent)
    builder.add_node("itinerary_reviewer", itinerary_reviewer)
    builder.add_node("final_agent", final_agent)

    # 2. [Concept A]: Conditional Edge from START
    builder.add_conditional_edges(
        START,
        route_trip_type,
        {
            "flight_agent": "flight_agent",
            "hotel_agent": "hotel_agent"
        }
    )

    # 3. Flight -> Hotel
    builder.add_edge("flight_agent", "hotel_agent")

    # 4. Hotel -> Human Review Gate
    builder.add_edge("hotel_agent", "human_review")

    # 5. [Concept C]: Conditional Edge from Human Review (Proceed or Re-fetch Loop)
    builder.add_conditional_edges(
        "human_review",
        route_human_approval,
        {
            "flight_agent": "flight_agent",
            "hotel_agent": "hotel_agent",
            "itinerary_agent": "itinerary_agent"
        }
    )

    # 6. Itinerary -> Reviewer
    builder.add_edge("itinerary_agent", "itinerary_reviewer")

    # 7. [Concept B]: Conditional Edge for Feedback Loop (Cycle)
    builder.add_conditional_edges(
        "itinerary_reviewer",
        check_itinerary_review,
        {
            "itinerary_agent": "itinerary_agent",  # Loop back
            "final_agent": "final_agent"          # Proceed
        }
    )

    # 8. Final -> END
    builder.add_edge("final_agent", END)

    return builder


# =========================================================================
# Persistence / Checkpointer Setup (PostgreSQL with MemorySaver Fallback)
# =========================================================================

def get_checkpointer():
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        try:
            import psycopg
            from psycopg.rows import dict_row
            from langgraph.checkpoint.postgres import PostgresSaver

            if "sslmode=" not in database_url:
                separator = "&" if "?" in database_url else "?"
                database_url = f"{database_url}{separator}sslmode=require"

            conn = psycopg.connect(database_url, autocommit=True, row_factory=dict_row)
            checkpointer = PostgresSaver(conn)
            checkpointer.setup()
            return checkpointer
        except Exception as e:
            logger.warning(f"Could not connect to PostgreSQL ({e}). Using in-memory checkpointer.")
            return MemorySaver()
    else:
        return MemorySaver()


checkpointer = get_checkpointer()
builder = create_travel_graph()

# Standard Autonomous Execution Graph
travel_graph = builder.compile(checkpointer=checkpointer)

# [Concept C - Human-in-the-Loop]: Graph compiled with interrupt before human_review
# Pauses so human can inspect and approve flight/hotel options, or reject to re-fetch.
travel_graph_hitl = builder.compile(
    checkpointer=checkpointer,
    interrupt_before=["human_review"]
)


# =========================================================================
# Execution Functions for FastAPI / CLI
# =========================================================================

def run_travel_agent(user_input: str, thread_id: str | None = None, require_human_approval: bool = False):
    """
    Executes the travel graph.
    - If require_human_approval=False: Runs full graph autonomously to completion.
    - If require_human_approval=True: Pauses before itinerary_agent (HITL), returns flight/hotel options for review.
    """
    # Sanitize and normalize input
    clean_input = " ".join(user_input.strip().split())

    if not thread_id:
        thread_id = f"user_{uuid.uuid4().hex}"

    config = {"configurable": {"thread_id": thread_id}}

    initial_state = {
        "messages": [HumanMessage(content=clean_input)],
        "user_query": clean_input,
        "trip_type": "flight_trip" if "road" not in user_input.lower() and "staycation" not in user_input.lower() else "local_or_hotel_only",
        "flight_results": "",
        "hotel_results": "",
        "itinerary": "",
        "itinerary_review_count": 0,
        "review_feedback": "",
        "human_approved": not require_human_approval,
        "human_feedback": "",
        "llm_calls": 0,
    }

    if require_human_approval:
        # Run until the breakpoint (interrupt_before=["itinerary_agent"])
        result = travel_graph_hitl.invoke(initial_state, config=config)
        state = travel_graph_hitl.get_state(config)

        return {
            "status": "waiting_for_approval",
            "thread_id": thread_id,
            "next_node": list(state.next) if state.next else [],
            "flight_results": result.get("flight_results", ""),
            "hotel_results": result.get("hotel_results", ""),
            "message": "Flight & Hotel research complete. Please review and call resume_travel_agent to proceed.",
            "llm_calls": result.get("llm_calls", 0)
        }
    else:
        # Run autonomously to END
        result = travel_graph.invoke(initial_state, config=config)
        final_answer = result["messages"][-1].content if result.get("messages") else ""

        return {
            "status": "completed",
            "thread_id": thread_id,
            "answer": final_answer,
            "flight_results": result.get("flight_results", ""),
            "hotel_results": result.get("hotel_results", ""),
            "itinerary": result.get("itinerary", ""),
            "llm_calls": result.get("llm_calls", 0),
        }


def resume_travel_agent(thread_id: str, approved: bool = True, human_feedback: str = ""):
    """
    [Concept C - Resume from HITL Breakpoint]:
    Resumes an interrupted graph after human review.
    - If approved=True: Proceeds to itinerary_agent and completes the plan.
    - If approved=False: Loops back to re-fetch flights/hotels using human_feedback and pauses again.
    """
    config = {"configurable": {"thread_id": thread_id}}

    # Always update state with human decision and feedback
    travel_graph_hitl.update_state(
        config,
        {
            "human_approved": approved,
            "human_feedback": human_feedback
        }
    )

    # Resume graph execution by invoking with None
    result = travel_graph_hitl.invoke(None, config=config)
    state = travel_graph_hitl.get_state(config)

    # If paused again at human_review (because approved=False triggered a re-search loop)
    if state.next:
        return {
            "status": "waiting_for_approval",
            "thread_id": thread_id,
            "next_node": list(state.next),
            "flight_results": result.get("flight_results", ""),
            "hotel_results": result.get("hotel_results", ""),
            "message": "Re-fetched options based on your feedback. Please review and approve to proceed.",
            "llm_calls": result.get("llm_calls", 0),
        }

    final_answer = result["messages"][-1].content if result.get("messages") else ""

    return {
        "status": "completed",
        "thread_id": thread_id,
        "answer": final_answer,
        "flight_results": result.get("flight_results", ""),
        "hotel_results": result.get("hotel_results", ""),
        "itinerary": result.get("itinerary", ""),
        "llm_calls": result.get("llm_calls", 0),
    }
