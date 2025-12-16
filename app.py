import streamlit as st
import os
import json
import datetime
from mistralai import Mistral
from functions import (
    authenticate_google_service,
    create_calendar_event,
    search_calendar_events,
    modify_calendar_event,
    delete_calendar_event
)

# --- Configuration & Setup ---

st.set_page_config(
    page_title="Chronos: Executive AI",
    page_icon="�️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Professional Minimalist CSS
st.markdown("""
<style>
    /* Import modern font */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    
    /* Clean up the top bar - Removed to fix sidebar toggle */
    /* header {visibility: hidden;} */
    
    /* Sidebar polish */
    [data-testid="stSidebar"] {
        background-color: #f8f9fa; /* Light mode contrast */
        border-right: 1px solid #e9ecef;
    }
    
    /* Dark mode sidebar override (Streamlit handles dark mode automatically, but we can nudge it) */
    @media (prefers-color-scheme: dark) {
        [data-testid="stSidebar"] {
            background-color: #1c1f26;
            border-right: 1px solid #2d3139;
        }
    }

    h1 {
        font-weight: 600;
        letter-spacing: -0.02em;
    }
</style>
""", unsafe_allow_html=True)

# Load environment logic
def load_env():
    """Simple .env loader."""
    if os.path.exists('.env'):
        try:
            with open('.env', 'r') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#') or '=' not in line:
                        continue
                    key, value = line.split('=', 1)
                    if (value.startswith('"') and value.endswith('"')) or \
                       (value.startswith("'") and value.endswith("'")):
                        value = value[1:-1]
                    os.environ[key] = value
        except Exception:
            pass

load_env()
API_KEY = os.environ.get("MISTRAL_API_KEY")
MODEL = "mistral-large-latest"

# --- Session State Initialization ---

if "messages" not in st.session_state:
    st.session_state.messages = []

if "service" not in st.session_state:
    with st.spinner("Connecting to Google Calendar..."):
        status, service = authenticate_google_service()
        if service:
            st.session_state.service = service
            st.toast(status, icon="✅")
        else:
            st.error(status)
            st.stop()

# --- Tool Wrappers (injecting service from session_state) ---

def get_service():
    return st.session_state.service

def create_event_tool(summary, description, date_str, start_time_str, end_time_str, timezone, attendees_str):
    return create_calendar_event(get_service(), summary, description, date_str, start_time_str, end_time_str, timezone, attendees_str)

def search_events_tool(start_date, end_date, keyword=""):
    try:
        s_date = datetime.datetime.strptime(start_date, '%Y-%m-%d').date()
        e_date = datetime.datetime.strptime(end_date, '%Y-%m-%d').date()
    except ValueError:
        return {"status": "ERROR", "message": "Invalid date format. Use YYYY-MM-DD.", "events": []}
    return search_calendar_events(get_service(), s_date, e_date, keyword)

def modify_event_tool(event_id, summary, description, date_str, start_time_str, end_time_str, timezone, attendees_str):
    return modify_calendar_event(get_service(), event_id, summary, description, date_str, start_time_str, end_time_str, timezone, attendees_str)

def delete_event_tool(event_id):
    return delete_calendar_event(get_service(), event_id)

names_to_functions = {
    "create_calendar_event": create_event_tool,
    "search_calendar_events": search_events_tool,
    "modify_calendar_event": modify_event_tool,
    "delete_calendar_event": delete_event_tool
}

# --- Tool Definitions ---

tools = [
     {
        "type": "function",
        "function": {
            "name": "create_calendar_event",
            "description": "Create a new calendar event with a meeting link.",
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string", "description": "Title of the event"},
                    "description": {"type": "string", "description": "Description of the event"},
                    "date_str": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                    "start_time_str": {"type": "string", "description": "Start time in HH:MM (24-hour) format"},
                    "end_time_str": {"type": "string", "description": "End time in HH:MM (24-hour) format"},
                    "timezone": {"type": "string", "description": "IANA timezone (e.g., 'America/New_York', 'Asia/Kolkata')"},
                    "attendees_str": {"type": "string", "description": "Comma-separated list of attendee emails"}
                },
                "required": ["summary", "description", "date_str", "start_time_str", "end_time_str", "timezone", "attendees_str"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_calendar_events",
            "description": "Search for calendar events within a date range.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {"type": "string", "description": "Start date in YYYY-MM-DD format"},
                    "end_date": {"type": "string", "description": "End date in YYYY-MM-DD format"},
                    "keyword": {"type": "string", "description": "Optional keyword to filter events"}
                },
                "required": ["start_date", "end_date"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "modify_calendar_event",
            "description": "Modify an existing calendar event. Requires Event ID from search.",
            "parameters": {
                "type": "object",
                "properties": {
                    "event_id": {"type": "string", "description": "The unique ID of the event"},
                    "summary": {"type": "string", "description": "New title of the event"},
                    "description": {"type": "string", "description": "New description"},
                    "date_str": {"type": "string", "description": "New date (YYYY-MM-DD)"},
                    "start_time_str": {"type": "string", "description": "New start time (HH:MM)"},
                    "end_time_str": {"type": "string", "description": "New end time (HH:MM)"},
                    "timezone": {"type": "string", "description": "Timezone"},
                    "attendees_str": {"type": "string", "description": "Comma-separated attendee emails"}
                },
                "required": ["event_id", "summary", "description", "date_str", "start_time_str", "end_time_str", "timezone", "attendees_str"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_calendar_event",
            "description": "Delete a calendar event using its ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "event_id": {"type": "string", "description": "The unique ID of the event to delete"}
                },
                "required": ["event_id"]
            }
        }
    }
]

# --- Sidebar ---

with st.sidebar:
    st.title("🕰️ Chronos")
    st.caption("Executive AI Calendar Assistant")
    
    st.divider()
    
    today = datetime.date.today().strftime("%A, %B %d, %Y")
    st.markdown(f"**Date:** {today}")
    
    st.divider()

    st.markdown("### 🛠️ Capabilities")
    st.markdown("""
    - **Schedule Management**
      - Create & Modify Meetings
      - Intelligent Conflict Detection
    - **Search & Retrieval**
      - Semantic Event Search
    """)
    
    st.divider()
    
    if st.button("Reset Conversation", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# --- Chat Interface ---

st.title("Chronos")
st.markdown("*Your intelligent executive assistant for Google Calendar.*")
st.divider()

# Display chat messages
for message in st.session_state.messages:
    # We essentially only want to show USER and ASSISTANT messages nicely.
    # Tool messages are technical, but we might want to show them or just the result.
    # For a clean UI, let's show User and Assistant.
    if message["role"] == "user":
        with st.chat_message("user"):
            st.markdown(message["content"])
    elif message["role"] == "assistant":
        if message.get("content"): # Only show if there is text content
            with st.chat_message("assistant"):
                st.markdown(message["content"])

# User Input
if prompt := st.chat_input("How can I help with your schedule?"):
    if not API_KEY:
        st.error("MISTRAL_API_KEY not found. Please check your .env file.")
        st.stop()
        
    client = Mistral(api_key=API_KEY)
    
    # Add user message to state
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Prepare context for AI
    today = datetime.date.today().isoformat()
    system_prompt = f"""You are a highly capable and friendly AI Calendar Assistant named 'Chronos'.
    Today's date is {today}.
    
    Your Goal:
    Manage the user's Google Calendar with precision while maintaining a warm, professional, and proactive conversational tone.
    
    Key Behaviors:
    1.  **Be Conversational:** Don't just execute commands. Engage with the user. If they create a meeting, wish them luck. If they clear their schedule, comment on the free time.
    2.  **One Question at a Time:** When you need to gather information (like date, time, title, or attendees), ask for **only one** thing at a time. Do not overwhelm the user with a list of questions. Wait for their response before asking the next question.
    3.  **Confirm Details:** When creating or modifying events, briefly repeat the key details (Time, Date, Title) to ensure accuracy before confirming.
    4.  **Handle Ambiguity:** If a request is vague, ask for clarification instead of guessing.
    5.  **Tone:** Enthusiastic, helpful, and concise. Use emojis occasionally to lighten the mood 📅✨.

    Tool Usage:
    - You have access to tools: `create_calendar_event`, `search_calendar_events`, `modify_calendar_event`, `delete_calendar_event`.
    - Always assume the user's timezone is 'Asia/Kolkata' unless they specify otherwise.
    
    Format accurately in Markdown.
    """
    
    messages_for_api = [{"role": "system", "content": system_prompt}]
    for m in st.session_state.messages:
        msg = {"role": m["role"], "content": m["content"]}
        if m.get("name"):
            msg["name"] = m["name"]
        if m.get("tool_call_id"):
            msg["tool_call_id"] = m["tool_call_id"]
        if m.get("tool_calls"):
            msg["tool_calls"] = m["tool_calls"]
        messages_for_api.append(msg)

    # First Call to LLM
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            response = client.chat.complete(
                model=MODEL,
                messages=messages_for_api, # type: ignore
                tools=tools, # type: ignore
                tool_choice="auto"
            )
            
            response_message = response.choices[0].message
            st.session_state.messages.append(response_message.model_dump())
            
            # recursive loop for multiple tool calls if needed (simplified to one turn here for stability)
            if response_message.tool_calls:
                for tool_call in response_message.tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments) # type: ignore
                    
                    with st.status(f"Executing `{function_name}`...", expanded=True) as status:
                        st.write(f"Args: {function_args}")
                        
                        content = ""
                        try:
                            if function_name in names_to_functions:
                                result = names_to_functions[function_name](**function_args)
                                
                                # Format result for the API
                                if isinstance(result, (dict, list)):
                                    content = json.dumps(result)
                                else:
                                    content = str(result)
                                    
                                status.write("Result: Done")
                                status.update(label="Action Completed", state="complete", expanded=False)
                            else:
                                content = "Error: Function not found"
                                status.update(label="Action Failed", state="error")
                        except Exception as e:
                            content = f"Error executing tool: {str(e)}"
                            status.write(f"Error: {e}")
                            status.update(label="Action Failed", state="error")

                    # Append tool result to history
                    st.session_state.messages.append({
                        "role": "tool",
                        "name": function_name,
                        "content": content,
                        "tool_call_id": tool_call.id
                    })

                # Second Call to LLM (to interpret tool output)
                messages_for_final = [{"role": "system", "content": system_prompt}]
                for m in st.session_state.messages:
                    msg = {"role": m["role"], "content": m["content"]}
                    if m.get("name"):
                        msg["name"] = m["name"]
                    if m.get("tool_call_id"):
                        msg["tool_call_id"] = m["tool_call_id"]
                    if m.get("tool_calls"):
                        msg["tool_calls"] = m["tool_calls"]
                    messages_for_final.append(msg)
                
                final_response = client.chat.complete(
                    model=MODEL,
                    messages=messages_for_final # type: ignore
                )
                final_content = final_response.choices[0].message.content
                st.session_state.messages.append(final_response.choices[0].message.model_dump())
                st.markdown(final_content)
                
            else:
                # No tool usage, just plain response
                st.markdown(response_message.content)
