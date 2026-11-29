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
  # Check if messages key exists in state values , return empty list if not
  return state.values.get("messages",[])


# ----------Session Initialization ---------
if "message_history" not in st.session_state:
  st.session_state['message_history'] = []

if "thread_id" not in st.session_state:
  st.session_state["thread_id"] = generate_thread_id()

add_thread(st.session_state["thread_id"])

# --------------------Sidebar---------------
st.sidebar.title("LangGraph MCP Chatbot")

if st.sidebar.button("New Chat"):
  reset_chat()

st.sidebar.header("My Conversations")
for thread_id in st.session_state["chat_threads"][::-1]:
  if st.sidebar.button(str(thread_id)):
    st.session_state["thread_id"] = thread_id
    messages = load_conversation(thread_id)

    temp_messages = []
    for msg in messages:
      role = 'user' if isinstance(msg,HumanMessage) else "assistant"
      temp_messages.append({"role":role,"content":msg.content})
    st.session_state["message_history"] = temp_messages

    #----------Main UI-------------------

# Render history
for message in st.session_state["message_history"]:
  with st.chat_message(message["role"]):
    st.text(message["content"])

user_input = st.chat_input("Type here")

if user_input:
  #Show user's message
  st.session_state["message_history"].append({"role":"user","content":user_input})
  with st.chat_message("user"):
    st.text(user_input)

  CONFIG = {
    "configurable":{"thread_id":st.session_state["thread_id"]},
    "metadata":{"thread_id":st.session_state["thread_id"]},
    "run_name":"chat_turn",
  }

  # Assistant streaming block
  with st.chat_message("assistant"):
    # Use a mutable holder so the generator can set/modify it 
    status_holder = {"box":None}

    def ai_only_stream():
      event_queue:queue.Queue = queue.Queue()

      try:
        async for message_chunk, metadata in chatbot.astream(
          {"messages":[HumanMessage(content=user_input)]},
          config=CONFIG,
          stream_mode="messages",
        ):
          event_queue.put((message_chunk,metadata))
      except Exception  as exc:
        event_queue.put(("error",exc))