from __future__ import annotations
"""Tool registry for managing available agent tools."""
from src.models import ToolDefinition

class ToolRegistry:
    """Simple in-memory tool registry."""
    
    def __init__(self):
        self._tools: dict[str, ToolDefinition] = {}
    
    def register(self, tool: ToolDefinition) -> None:
        """Register a tool definition."""
        self._tools[tool.name] = tool
        
    def get(self, name: str) -> ToolDefinition | None:
        """Get a tool definition by name."""
        return self._tools.get(name)
        
    def list_all(self) -> list[ToolDefinition]:
        """List all registered tools."""
        return list(self._tools.values())
        
    def get_mcp_tools(self) -> list[dict]:
        """Get all tools in MCP format."""
        return [tool.to_mcp_tool() for tool in self._tools.values()]
    
    @classmethod
    def create_default(cls) -> 'ToolRegistry':
        """Create registry with all default tools."""
        registry = cls()
        from src.tools.definitions import get_all_tools
        for tool in get_all_tools():
            registry.register(tool)
        return registry
