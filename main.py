from fastmcp import FastMCP
import tools
import sys
import logging

# Все логи → stderr, stdout остаётся чистым
logging.basicConfig(stream=sys.stderr)

mcp = FastMCP("Yougile Task Manager")

tools.mcp = mcp
tools.register_tools()

if __name__ == "__main__":
    if "--stdio" in sys.argv:
        mcp.run(transport="stdio")
    else:
        mcp.run(transport="http", host="192.168.4.239", port=8000)
