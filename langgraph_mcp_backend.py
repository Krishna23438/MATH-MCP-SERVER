
from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage
from langchain_groq import ChatGroq
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_core.tools import tool, BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from dotenv import load_dotenv

import aiosqlite
import requests
import asyncio
import threading
import os

load_dotenv()

# ================= ASYNC EVENT LOOP =================

_ASYNC_LOOP = asyncio.new_event_loop()

_ASYNC_THREAD = threading.Thread(
    target=_ASYNC_LOOP.run_forever,
    daemon=True
)
_ASYNC_THREAD.start()


def _submit_async(coro):
    return asyncio.run_coroutine_threadsafe(coro, _ASYNC_LOOP)


def run_async(coro):
    return _submit_async(coro).result()


def submit_async_task(coro):
    return _submit_async(coro)


# ================= LLM =================

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0.7
)


# ================= NORMAL TOOLS =================

search_tool = DuckDuckGoSearchRun(region="us-en")


@tool
def get_stock_price(symbol: str) -> dict:
    """Fetch the latest stock price for a given stock symbol."""

    url = "https://www.alphavantage.co/query"

    response = requests.get(
        url,
        params={
            "function": "GLOBAL_QUOTE",
            "symbol": symbol,
            "apikey": os.getenv("ALPHA_VANTAGE_API_KEY")
        },
        timeout=15
    )

    response.raise_for_status()
    return response.json()


# ================= MCP CLIENT =================

client = MultiServerMCPClient(
    {
        "math": {
            "transport": "stdio",
            "command": r"C:\Users\Krishna gupta\OneDrive\Desktop\MATH-MCP-SERVER\.venv\Scripts\python.exe",
            "args": [
                r"C:\Users\Krishna gupta\OneDrive\Desktop\MATH-MCP-SERVER\main.py"
            ]
        }
    }
)


async def load_mcp_tools():
    return await client.get_tools()


try:
    mcp_tools = run_async(load_mcp_tools())
    print("MCP tools loaded:", [t.name for t in mcp_tools])

except Exception as e:
    print("MCP connection error:", e)
    mcp_tools = []


# ================= COMBINE ALL TOOLS =================

# IMPORTANT: Use + instead of nesting mcp_tools inside a list.

tools = [
    search_tool,
    get_stock_price,
] + mcp_tools

print("All available tools:", [t.name for t in tools])


# Bind tools to Groq
llm_with_tools = llm.bind_tools(tools)


# ================= STATE =================

class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


# ================= NODES =================

async def chat_node(state: ChatState):
    messages = state["messages"]

    response = await llm_with_tools.ainvoke(messages)

    return {"messages": [response]}


tool_node = ToolNode(tools)


# ================= CHECKPOINTER =================

async def _init_checkpointer():
    conn = await aiosqlite.connect(database="chatbot.db")
    return AsyncSqliteSaver(conn)


checkpointer = run_async(_init_checkpointer())


# ================= GRAPH =================

graph = StateGraph(ChatState)

graph.add_node("chat_node", chat_node)
graph.add_node("tools", tool_node)

graph.add_edge(START, "chat_node")

graph.add_conditional_edges(
    "chat_node",
    tools_condition
)

graph.add_edge("tools", "chat_node")

chatbot = graph.compile(checkpointer=checkpointer)


# ================= THREAD HELPERS =================

async def _alist_threads():
    all_threads = set()

    async for checkpoint in checkpointer.alist(None):
        all_threads.add(
            checkpoint.config["configurable"]["thread_id"]
        )

    return list(all_threads)


def retrieve_all_threads():
    return run_async(_alist_threads())
