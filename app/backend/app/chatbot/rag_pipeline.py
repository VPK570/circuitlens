"""
RAG pipeline — retrieves context, builds prompt, calls Gemini, persists reply.
"""

from __future__ import annotations

import logging

import google.generativeai as genai

from app.chatbot.prompt_templates import SYSTEM_PROMPT, build_user_message
from app.chatbot.retriever import retrieve_context
from app.config import get_settings
from app.db.repositories.chat_repo import append_message
from app.db.repositories.circuit_repo import CircuitRepository
from app.schemas.chat import ChatMessage, ChatRole

logger = logging.getLogger(__name__)


async def run_chat(
    circuit_id: str,
    user_message: str,
    repo: CircuitRepository,
) -> str:
    """
    Full RAG turn:
    1. Retrieve circuit payload + history
    2. Build Gemini prompt
    3. Call Gemini
    4. Persist user message + reply
    5. Return reply string
    """
    settings = get_settings()
    genai.configure(api_key=settings.google_api_key)
    model = genai.GenerativeModel(
        model_name=settings.gemini_model,
        system_instruction=SYSTEM_PROMPT,
    )

    payload, history = await retrieve_context(circuit_id, repo)

    full_prompt = build_user_message(payload, history, user_message)

    try:
        response = model.generate_content(full_prompt)
        reply = response.text.strip()
    except Exception as exc:
        logger.error("Gemini chat failed: %s", exc)
        reply = "Sorry, I was unable to process your question right now. Please try again."

    # Persist both turns
    user_msg = ChatMessage(role=ChatRole.USER, content=user_message)
    assistant_msg = ChatMessage(role=ChatRole.ASSISTANT, content=reply)
    await append_message(circuit_id, user_msg)
    await append_message(circuit_id, assistant_msg)

    return reply
