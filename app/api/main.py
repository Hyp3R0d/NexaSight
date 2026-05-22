from fastapi import FastAPI, APIRouter, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uuid
import asyncio

app = FastAPI(title="NexaSight DevLLMOps API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_router = APIRouter(prefix="/api")

from app.core.schemas import AgentRequest
from app.orchestration.graph import compile_agent_graph
from langgraph.checkpoint.memory import MemorySaver
import traceback
import logging

logger = logging.getLogger(__name__)

# Compile a global agent graph with an in-memory checkpointer
global_checkpointer = MemorySaver()
agent_graph = compile_agent_graph(checkpointer=global_checkpointer)

def build_response(data=None, error=None, trace_id=None):
    return {
        "success": error is None,
        "data": data or {},
        "error": error,
        "trace_id": trace_id or str(uuid.uuid4()),
        "request_id": str(uuid.uuid4())
    }

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global exception: {traceback.format_exc()}")
    return JSONResponse(
        status_code=500,
        content=build_response(error={"code": "500", "message": str(exc), "recoverable": False})
    )

@api_router.get("/health")
def health_check():
    return build_response(data={"status": "ok", "version": "2.0.0"})

@api_router.get("/capabilities")
def get_capabilities():
    return build_response(data={
        "features": ["multimodal", "multi_agent", "rag", "mcp_tools", "qwen_agent", "devllmops"]
    })

@api_router.post("/tasks")
async def create_task(request: Request):
    body = await request.json()
    task_id = str(uuid.uuid4())
    
    task_desc = body.get("task_description", "")
    agent_req = AgentRequest(request_id=task_id, task_description=task_desc)
    
    config = {"configurable": {"thread_id": task_id, "checkpoint_ns": ""}}
    
    # Initialize the state for the graph
    initial_state = {
        "request": agent_req,
        "messages": [],
        "next_node": "",
        "interrupt_flag": False,
        "team_state": None,
        "current_agent_id": None,
        "handoff_request": None,
        "error": None,
        "multimodal_context": {},
        "rag_context": {}
    }
    
    # We run the graph asynchronously using asyncio.to_thread since standard invoke is synchronous
    async def run_task():
        try:
            # We trigger the graph execution asynchronously so we don't block the FastAPI event loop.
            await asyncio.to_thread(agent_graph.invoke, initial_state, config)
        except Exception as e:
            logger.error(f"Graph execution failed: {traceback.format_exc()}")
            
    asyncio.create_task(run_task())
    
    return build_response(data={"task_id": task_id, "status": "running"})

@api_router.get("/tasks/{task_id}")
def get_task(task_id: str):
    config = {"configurable": {"thread_id": task_id, "checkpoint_ns": ""}}
    
    try:
        # Get the state from the checkpointer
        state_snapshot = agent_graph.get_state(config)
        if not state_snapshot or not state_snapshot.values:
            raise HTTPException(status_code=404, detail="Task not found or not initialized yet")
            
        values = state_snapshot.values
        next_nodes = state_snapshot.next
        
        # Determine status based on graph execution
        status = "running"
        if not next_nodes:
            status = "completed"
        
        # Check if error occurred
        if values.get("error"):
            status = "error"
            
        # Get result from messages or synthesis
        result = "Running..."
        if status == "completed":
            result = values.get("final_output", "Task completed successfully, but no output was generated.")
            
        return build_response(data={
            "id": task_id,
            "status": status,
            "result": result,
            "next_nodes": next_nodes,
            "current_node": values.get("next_node", "")
        })
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching task: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

from app.tools.mcp_gateway import MCPGateway
from app.tools.schemas import MCPServerConfig

# Initialize global MCP Gateway with mock servers for Phase 2 E2E
mcp_gateway = MCPGateway(configs=[
    MCPServerConfig(name="local_file_server", command="mock"),
    MCPServerConfig(name="web_server", command="mock")
])

@api_router.get("/tools")
def get_tools():
    # Use real gateway to fetch tools
    tools = mcp_gateway.discover_tools()
    
    tools_list = []
    for t in tools:
        tools_list.append({
            "name": t.name,
            "description": t.description,
            "source": t.source,
            "parameters": t.parameters
        })
        
    return build_response(data={"tools": tools_list})

@api_router.get("/traces")
def get_traces():
    # Attempt to fetch all trace threads from checkpointer
    traces = []
    # LangGraph MemorySaver does not have a simple `.list()` so we return a placeholder in this phase
    return build_response(data={"traces": traces})

app.include_router(api_router)

# Mount frontend if it exists
import os
from fastapi.staticfiles import StaticFiles
frontend_dist = os.path.join(os.path.dirname(__file__), "../../../frontend/dist")
if os.path.exists(frontend_dist):
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
