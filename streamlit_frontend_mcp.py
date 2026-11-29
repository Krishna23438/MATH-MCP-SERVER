import queue 
import uuid
import streamlit as st
from langgraph_mcp_backend  import chatbot, retrieve_all_threads , submit_async_task
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

# ---------Utilities----------------
def generate_thread_id():
  return uuid.uuid4()

def reset_chat():
  thread_id = generate_thread_id()
  st.session_state["thread_id"] = thread_id
  add_thread(thread_id)
  st.session_state["message_history"] = []

def add_thread(thread_id):
  if thread_id not in st.session_state['chat_threads']:
    st.session_state["chat_threads"].append(thread_id)

def load_conversation(thread_id):
  state = chatbot.get_state(config={'configurable':{"thread_id":thread_id}})
  