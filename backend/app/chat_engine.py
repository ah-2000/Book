"""
AI Chat Engine - Contextual Q&A over book chapters and vector embeddings.
"""
import logging
import os
import json
from pathlib import Path
from typing import List, Dict, Optional, Any

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

logger = logging.getLogger(__name__)

class ChatEngine:
    def __init__(self, books_engine, tts_engine):
        self.books_engine = books_engine
        self.tts_engine = tts_engine

    def _get_llm(self, provider: str, model_name: Optional[str] = None):
        provider = provider.lower() if provider else "openai"
        try:
            if provider == "gemini":
                from langchain_google_genai import ChatGoogleGenerativeAI
                return ChatGoogleGenerativeAI(model="gemini-1.5-flash", temperature=0.3)
            elif provider == "claude":
                from langchain_anthropic import ChatAnthropic
                return ChatAnthropic(model="claude-3-haiku-20240307", temperature=0.3)
            elif provider == "ollama":
                from langchain_ollama import ChatOllama
                m_name = model_name if model_name else "llama3"
                ollama_base = os.getenv("OLLAMA_BASE_URL", "http://154.57.211.128:11434").rstrip('/')
                return ChatOllama(base_url=ollama_base, model=m_name, temperature=0.3)
            else: # Default to OpenAI
                from langchain_openai import ChatOpenAI
                return ChatOpenAI(model="gpt-4o-mini", temperature=0.3)
        except ImportError as ie:
            logger.error(f"Missing library for {provider}: {ie}")
            raise
        except Exception as e:
            logger.error(f"Failed to load LLM {provider}: {e}")
            raise

    def _get_word_timings(self, book_id: str, chapter_number: int) -> List[dict]:
        """Fetch word timings from the TTS metadata if it exists."""
        tts_voice = os.getenv("TTS_VOICE", "en-US-ChristopherNeural")
        meta_path = self.tts_engine.get_audio_path(book_id, chapter_number, tts_voice).with_suffix('.meta.json')
        if meta_path.exists():
            try:
                with open(meta_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get('word_timings', [])
            except Exception as e:
                logger.error(f"Failed to read word timings for chat context: {e}")
        return []

    def _build_timestamped_text(self, text: str, word_timings: List[dict]) -> str:
        """Injects [Time: MM:SS] markers roughly every 30 seconds into the text context."""
        if not word_timings:
            return text
            
        words = []
        last_interval = -1
        
        for w in word_timings:
            start = w.get('start_time', 0)
            # Add a timestamp marker every 30 seconds
            interval = int(start // 30)
            if interval > last_interval:
                mins = int(start // 60)
                secs = int(start % 60)
                words.append(f"\n[Time: {mins:02d}:{secs:02d}]")
                last_interval = interval
                
            words.append(w.get('word', ''))
            
        return " ".join(words).replace(" \n", "\n").replace("\n ", "\n")

    def chat(self, book_id: str, query: str, history: List[dict], 
             chapter_number: Optional[int] = None, current_time: Optional[float] = None,
             model_provider: str = "openai", model_name: Optional[str] = None) -> str:
        
        try:
            llm = self._get_llm(model_provider, model_name)
        except Exception as e:
            return f"Failed to initialize the {model_provider} model. Ensure library is installed and API keys are set. Error: {e}"

        book_meta = self.books_engine.get_book_details(book_id)
        if not book_meta:
            return "Sorry, I could not find information on this book."

        # Build Context
        context_parts = []
        context_parts.append(f"Book: {book_meta['title']} by {book_meta['author']}")
        context_parts.append(f"Description: {book_meta['description']}")
        
        # Audio specific context
        audio_context = ""
        if current_time is not None:
            mins = int(current_time // 60)
            secs = int(current_time % 60)
            audio_context = f"\nThe user is currently listening to the audio at {mins:02d}:{secs:02d}."

        # If a specific chapter is provided, inject its text
        if chapter_number is not None:
            ch_data = self.books_engine.get_chapter_content(book_id, chapter_number)
            if ch_data:
                context_parts.append(f"Current Chapter: Chapter {chapter_number}: {ch_data['chapter_title']}")
                context_parts.append(f"Chapter Principle/Theme: {ch_data.get('principle', '')}")
                
                # Try getting timestamps to blend into text
                timings = self._get_word_timings(book_id, chapter_number)
                if timings:
                    chapter_text = self._build_timestamped_text(ch_data['content'], timings)
                    context_parts.append(f"\n--- CHAPTER CONTENT WITH TIMESTAMPS ---\n{chapter_text}\n--- END CHAPTER CONTENT ---")
                    context_parts.append("\nThe timestamps [Time: MM:SS] indicate when the following text is spoken in the audio.")
                else:
                    context_parts.append(f"\n--- CHAPTER CONTENT ---\n{ch_data['content'][:15000]}\n--- END CHAPTER CONTENT ---")

                if audio_context:
                    context_parts.append(audio_context)
                    context_parts.append("If the user asks to explain a specific time segment (e.g., 'from 2:00 to 5:00'), find the corresponding text markers and summarize/explain that specific part.")
            else:
                context_parts.append("The requested chapter content could not be loaded.")
        else:
            context_parts.append("The user is asking a general question about the book. (No specific chapter is actively playing).")
            
        # Build System Prompt
        sys_prompt = (
            "You are a helpful and knowledgeable audiobook assistant. You help users understand the book they are listening to.\n\n"
            "CONTEXT:\n" + "\n".join(context_parts) + 
            "\n\nINSTRUCTIONS:\n"
            "1. Answer the user's question accurately using the provided context.\n"
            "2. If the user asks about a specific time range in the audio, use the [Time: MM:SS] markers in the text to locate the relevant content and explain it.\n"
            "3. Keep your answers concise, engaging, and directly related to the book's content.\n"
            "4. Format your response cleanly using markdown (bolding, bullet points) if helpful.\n"
            "5. HIGH PRIORITY LANGUAGE RULE:\n"
            "   - If the user writes their question using conversational Urdu or Hindi that is written with the English A-Z alphabet (e.g. 'mujy is bary mai batao'), this is called **Roman Urdu / Hinglish**.\n"
            "   - If they do this, or explicitly ask for 'roman urdu', you MUST respond in EXACTLY that same **Roman Urdu** format.\n"
            "   - ABSOLUTELY DO NOT respond in pure English if asked in Roman Urdu.\n"
            "   - ABSOLUTELY DO NOT respond using the Arabic/Urdu script (like ا, ب, ت). Only use the English A-Z alphabet (like 'aap ki baat theek hai')."
        )

        messages = [SystemMessage(content=sys_prompt)]
        
        # Add history
        for msg in history[-6:]: # Keep last 6 messages
            role = msg.get('role', 'user')
            content = msg.get('content', '')
            if role == 'user':
                messages.append(HumanMessage(content=content))
            elif role == 'ai':
                messages.append(AIMessage(content=content))
                
        # Add current query
        messages.append(HumanMessage(content=query))

        try:
            response = llm.invoke(messages)
            return response.content
        except Exception as e:
            logger.error(f"LLM Chat Error: {e}")
            return f"I encountered an error while trying to process your request: {e}"
