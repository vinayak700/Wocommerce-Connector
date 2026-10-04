from fastapi import APIRouter, Request, HTTPException

router = APIRouter(prefix="/api/tools", tags=["tools"])

@router.get("/")
async def list_tools(request: Request):
    registry = request.app.state.registry
    tools = registry.list_all()
    return {"tools": [t.model_dump() for t in tools], "count": len(tools)}

@router.post("/{tool_name}/execute")
async def execute_tool(request: Request, tool_name: str, body: dict):
    registry = request.app.state.registry
    if not registry.get(tool_name):
        raise HTTPException(404, f"Tool '{tool_name}' not found")
    executor = request.app.state.executor
    try:
        result = await executor.execute(tool_name, body)
        return result.model_dump()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
