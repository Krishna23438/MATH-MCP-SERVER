from __future__ import annotations

import os
import sqlite3
import tempfile
from typing import Annotated , Any, Dict, Optional, TypedDict
from dotenv import load_dotenv

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_core.tools import tool
from langchain_groq import ChatGroq

from langgraph.graph import StateGraph, START, END
from langchain_community.tools import DuckDuckGoSearchRun
from typing import Annotated, TypedDict
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, BaseMessage,SystemMessage
from dotenv import load_dotenv
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.tools import tool
from langgraph.prebuilt import ToolNode,tools_condition
import requests

load_dotenv()

# 1. LLM + embeddings
llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0.7
)

# 2. PDF retriever store (per thread)

_THREAD_RETRIEVERS: Dict[str,Any] = {}
_THREAD_METADATA: Dict[str,Dict] = {}

def _get_retriever(thread_id: Optional[str]):
  """Fetch the retriever for a thread if available."""
  if thread_id and thread_id in _THREAD_RETRIEVERS:
    return _THREAD_RETRIEVERS[thread_id]
  return None


def ingect_pdf():
