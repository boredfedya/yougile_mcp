"""
Yougile MCP Server — совместим с fastmcp 2.13.3
"""

from fastmcp import FastMCP
import tools


mcp = FastMCP("Yougile Task Manager")


tools.mcp = mcp
tools.register_tools()

import sys


if __name__ == "__main__":
    if "--stdio" in sys.argv or "--dev" in sys.argv:
        mcp.run(transport="stdio")
    else:
        try:
            mcp.run(transport="http", host="127.0.0.1", port=8000, inspector=True)
        except TypeError:
            # Fallback без inspector
            mcp.run(transport="http", host="127.0.0.1", port=8000)