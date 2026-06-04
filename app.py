# app.py
import streamlit as st
from agent import run_agent

st.set_page_config(page_title="Qwen Agent", page_icon="🤖")
st.title("🤖 Qwen Agent – Local AI Assistant")

# Initialize chat history
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": "You are Qwen, a helpful assistant. Use the supplied tools when necessary."}
    ]

# Display chat history
for msg in st.session_state.messages[1:]:  # skip system message
    if msg["role"] == "user":
        with st.chat_message("user"):
            st.markdown(msg["content"])
    elif msg["role"] == "assistant":
        with st.chat_message("assistant"):
            st.markdown(msg["content"])
    elif msg["role"] == "tool":
        # Optionally show tool calls in expandable boxes
        with st.expander(f"🔧 Tool: {msg.get('name', 'unknown')}", expanded=False):
            st.code(msg["content"])

# React to user input
if prompt := st.chat_input("Ask something..."):
    # Add user message to history
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Call agent (we pass the entire message list so far)
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            # Copy messages to avoid modifying session_state directly during tool calls
            conversation = st.session_state.messages.copy()
            final_answer = run_agent(conversation, enable_thinking=False)
            st.markdown(final_answer)
    
    # Update session_state with the complete conversation (including tool messages)
    # run_agent appends tool and assistant messages to its local copy; we need to sync back.
    # Since run_agent appends to the passed list, we can update session_state with that.
    st.session_state.messages = conversation
    # The last assistant message is already in conversation, but we displayed it.
    # The session_state now includes tool messages, which will be shown on rerun.