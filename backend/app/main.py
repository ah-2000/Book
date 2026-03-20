"""
Books Audiobook Assistant - FastAPI Backend
Serves book data and generates TTS audio per chapter.
"""
import os
import logging
from typing import List, Optional, Dict
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from .books_engine import BooksEngine
from .tts_engine import TTSEngine
from .chat_engine import ChatEngine

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION
# =============================================================================

TTS_VOICE = os.getenv("TTS_VOICE", "en-US-ChristopherNeural")
TTS_RATE = os.getenv("TTS_RATE", "-5%")

# Available TTS voices with display info
AVAILABLE_VOICES = [
    {"id": "en-US-ChristopherNeural",  "name": "Christopher",  "gender": "Male",   "accent": "American"},
    {"id": "en-US-GuyNeural",          "name": "Guy",          "gender": "Male",   "accent": "American"},
    {"id": "en-US-EricNeural",         "name": "Eric",         "gender": "Male",   "accent": "American"},
    {"id": "en-US-DavisNeural",        "name": "Davis",        "gender": "Male",   "accent": "American"},
    {"id": "en-US-JasonNeural",        "name": "Jason",        "gender": "Male",   "accent": "American"},
    {"id": "en-US-JennyNeural",        "name": "Jenny",        "gender": "Female", "accent": "American"},
    {"id": "en-US-AriaNeural",         "name": "Aria",         "gender": "Female", "accent": "American"},
    {"id": "en-US-MichelleNeural",     "name": "Michelle",     "gender": "Female", "accent": "American"},
    {"id": "en-US-SaraNeural",         "name": "Sara",         "gender": "Female", "accent": "American"},
    {"id": "en-GB-RyanNeural",         "name": "Ryan",         "gender": "Male",   "accent": "British"},
    {"id": "en-GB-SoniaNeural",        "name": "Sonia",        "gender": "Female", "accent": "British"},
    {"id": "en-AU-WilliamNeural",      "name": "William",      "gender": "Male",   "accent": "Australian"},
    {"id": "en-AU-NatashaNeural",      "name": "Natasha",      "gender": "Female", "accent": "Australian"},
]

# =============================================================================
# PYDANTIC MODELS
# =============================================================================

class BookInfoModel(BaseModel):
    book_id: str
    title: str
    author: str
    description: str
    total_parts: Optional[int] = None
    total_chapters: int
    eight_things: List[str] = []

class PreliminarySection(BaseModel):
    section_id: Optional[str] = None
    title: str
    page_start: Optional[int] = None
    page_end: Optional[int] = None

class ChapterSummary(BaseModel):
    chapter_number: int
    chapter_title: str
    principle: str = ""
    page_start: Optional[int] = None
    page_end: Optional[int] = None

class PartInfo(BaseModel):
    part_number: int
    part_title: str
    page_start: Optional[int] = None
    page_end: Optional[int] = None
    chapters: List[ChapterSummary]

class BookDetails(BaseModel):
    book_id: str
    title: str
    author: str
    description: str
    eight_things: List[str] = []
    preliminary_sections: List[PreliminarySection] = []
    total_parts: int
    total_chapters: int
    parts: List[PartInfo]

class ChapterContent(BaseModel):
    chapter_number: int
    chapter_title: str
    principle: str = ""
    part_number: Optional[int] = None
    part_title: Optional[str] = None
    content: str
    page_start: Optional[int] = None
    page_end: Optional[int] = None

class HealthResponse(BaseModel):
    status: str
    total_books: int = 0
    tts_voice: str = ""

class VoiceInfo(BaseModel):
    id: str
    name: str
    gender: str
    accent: str
    is_default: bool = False

class AudioStatusResponse(BaseModel):
    book_id: str
    chapters: Dict[str, str]  # chapter_number -> "ready" | "generating" | "not_generated"

class AudioGenerateResponse(BaseModel):
    status: str
    chapter_number: int
    message: str

class ChatRequest(BaseModel):
    book_id: str
    query: str
    history: List[dict] = []
    chapter_number: Optional[int] = None
    current_time: Optional[float] = None
    model_provider: Optional[str] = "openai"
    model_name: Optional[str] = None

import requests

# =============================================================================
# APP SETUP
# =============================================================================

books_engine: Optional[BooksEngine] = None
tts_engine: Optional[TTSEngine] = None
chat_engine: Optional[ChatEngine] = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global books_engine, tts_engine, chat_engine

    # Initialize Books Data Engine
    try:
        books_engine = BooksEngine()
        books_engine.initialize()
    except Exception as e:
        logger.error(f"Failed to initialize books engine: {e}")
        books_engine = None

    # Initialize TTS Engine
    tts_engine = TTSEngine(voice=TTS_VOICE, rate=TTS_RATE)
    logger.info(f"TTS Engine ready (voice: {TTS_VOICE}, rate: {TTS_RATE})")

    # Initialize Chat Engine
    global chat_engine
    chat_engine = ChatEngine(books_engine=books_engine, tts_engine=tts_engine)

    yield
    logger.info("Shutting down")

app = FastAPI(
    title="Books Audiobook API",
    description="Audiobook assistant — browse books and listen to chapters via TTS",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =============================================================================
# BOOK DATA ENDPOINTS
# =============================================================================

@app.get("/api/health", response_model=HealthResponse)
async def health():
    """Health check"""
    return HealthResponse(
        status="ready" if (books_engine and books_engine.ready) else "error",
        total_books=len(books_engine.books) if books_engine else 0,
        tts_voice=TTS_VOICE
    )

@app.get("/api/voices", response_model=List[VoiceInfo])
async def get_voices():
    """Get list of all available TTS voices"""
    return [
        VoiceInfo(**v, is_default=(v["id"] == TTS_VOICE))
        for v in AVAILABLE_VOICES
    ]


@app.get("/api/books", response_model=List[BookInfoModel])
async def get_books():
    """Get list of all available books"""
    if not books_engine or not books_engine.ready:
        return []
    return books_engine.get_books_list()

@app.get("/api/books/{book_id}", response_model=BookDetails)
async def get_book_details(book_id: str):
    """Get book details with parts and chapters"""
    if not books_engine or not books_engine.ready:
        raise HTTPException(status_code=503, detail="Service not ready")

    details = books_engine.get_book_details(book_id)
    if not details:
        raise HTTPException(status_code=404, detail=f"Book '{book_id}' not found")

    return details

@app.get("/api/books/{book_id}/chapters/{chapter_number}", response_model=ChapterContent)
async def get_chapter_content(book_id: str, chapter_number: int):
    """Get full text content of a chapter"""
    if not books_engine or not books_engine.ready:
        raise HTTPException(status_code=503, detail="Service not ready")

    content = books_engine.get_chapter_content(book_id, chapter_number)
    if not content:
        raise HTTPException(status_code=404, detail=f"Chapter {chapter_number} not found")

    return content

@app.get("/api/books/{book_id}/chapters/{chapter_number}/text")
async def get_chapter_text(book_id: str, chapter_number: int, voice: Optional[str] = Query(default=None)):
    """Get plain text content and word timings of a chapter (for Read+Listen mode)"""
    if not books_engine or not books_engine.ready:
        raise HTTPException(status_code=503, detail="Service not ready")

    text = books_engine.get_chapter_text(book_id, chapter_number)
    if not text:
        raise HTTPException(status_code=404, detail=f"Chapter {chapter_number} not found")

    title = books_engine.get_chapter_title(book_id, chapter_number) or ""
    
    # Get word timings if available
    word_timings = tts_engine.get_word_timings(book_id, chapter_number, voice=voice)
    
    return {
        "chapter_number": chapter_number,
        "title": title,
        "text": text,
        "word_timings": word_timings
    }

# =============================================================================
# AUDIO / TTS ENDPOINTS
# =============================================================================

@app.get("/api/books/{book_id}/audio/status", response_model=AudioStatusResponse)
async def get_audio_status(book_id: str, voice: Optional[str] = Query(default=None)):
    """Get audio generation status for all chapters of a book"""
    if not books_engine or book_id not in books_engine.books:
        raise HTTPException(status_code=404, detail=f"Book '{book_id}' not found")

    book = books_engine.books[book_id]
    status = tts_engine.get_all_status(book_id, book.total_chapters, voice=voice)
    # Convert int keys to strings for JSON
    return AudioStatusResponse(
        book_id=book_id,
        chapters={str(k): v for k, v in status.items()}
    )

@app.post("/api/books/{book_id}/chapters/{chapter_number}/audio/generate",
          response_model=AudioGenerateResponse)
async def generate_chapter_audio(book_id: str, chapter_number: int,
                                  voice: Optional[str] = Query(default=None)):
    """Generate TTS audio for a specific chapter"""
    if not books_engine or not books_engine.ready:
        raise HTTPException(status_code=503, detail="Service not ready")

    if book_id not in books_engine.books:
        raise HTTPException(status_code=404, detail=f"Book '{book_id}' not found")

    # Check if already generating
    if tts_engine.is_generating(book_id, chapter_number, voice):
        return AudioGenerateResponse(
            status="generating",
            chapter_number=chapter_number,
            message="Audio generation already in progress"
        )

    # Check if already cached
    if tts_engine.is_generated(book_id, chapter_number, voice=voice):
        return AudioGenerateResponse(
            status="ready",
            chapter_number=chapter_number,
            message="Audio already available"
        )

    # Get chapter text
    text = books_engine.get_chapter_text(book_id, chapter_number)
    if not text:
        raise HTTPException(status_code=404, detail=f"Chapter {chapter_number} has no content")

    title = books_engine.get_chapter_title(book_id, chapter_number) or ""

    try:
        await tts_engine.generate_chapter_audio(text, book_id, chapter_number, title, voice=voice)
        return AudioGenerateResponse(
            status="ready",
            chapter_number=chapter_number,
            message="Audio generated successfully"
        )
    except Exception as e:
        logger.error(f"Audio generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Audio generation failed: {str(e)}")

@app.get("/api/books/{book_id}/chapters/{chapter_number}/audio")
async def get_chapter_audio(book_id: str, chapter_number: int,
                            voice: Optional[str] = Query(default=None)):
    """Stream the audio file for a chapter. Generates on-demand if not cached."""
    if not books_engine or not books_engine.ready:
        raise HTTPException(status_code=503, detail="Service not ready")

    if book_id not in books_engine.books:
        raise HTTPException(status_code=404, detail=f"Book '{book_id}' not found")

    text = books_engine.get_chapter_text(book_id, chapter_number)
    if not text:
        raise HTTPException(status_code=404, detail=f"Chapter {chapter_number} has no content")

    # Generate if not cached or if content has changed
    if not tts_engine.is_generated(book_id, chapter_number, content_text=text, voice=voice):
        title = books_engine.get_chapter_title(book_id, chapter_number) or ""
        try:
            await tts_engine.generate_chapter_audio(text, book_id, chapter_number, title, voice=voice)
        except Exception as e:
            logger.error(f"On-demand audio generation failed: {e}")
            raise HTTPException(status_code=500, detail=f"Audio generation failed: {str(e)}")

    audio_path = tts_engine.get_audio_path(book_id, chapter_number, voice)
    return FileResponse(
        path=str(audio_path),
        media_type="audio/mpeg",
        filename=f"chapter_{chapter_number}.mp3"
    )

@app.get("/api/books/{book_id}/chapters/{chapter_number}/audio/download")
async def download_chapter_audio(book_id: str, chapter_number: int,
                                  voice: Optional[str] = Query(default=None)):
    """Download the audio file for a chapter (Content-Disposition: attachment)."""
    if not books_engine or not books_engine.ready:
        raise HTTPException(status_code=503, detail="Service not ready")

    if book_id not in books_engine.books:
        raise HTTPException(status_code=404, detail=f"Book '{book_id}' not found")

    text = books_engine.get_chapter_text(book_id, chapter_number)
    if not text:
        raise HTTPException(status_code=404, detail=f"Chapter {chapter_number} has no content")

    # Generate if not cached or if content has changed
    if not tts_engine.is_generated(book_id, chapter_number, content_text=text, voice=voice):
        title = books_engine.get_chapter_title(book_id, chapter_number) or ""
        try:
            await tts_engine.generate_chapter_audio(text, book_id, chapter_number, title, voice=voice)
        except Exception as e:
            logger.error(f"On-demand audio generation failed: {e}")
            raise HTTPException(status_code=500, detail=f"Audio generation failed: {str(e)}")

    audio_path = tts_engine.get_audio_path(book_id, chapter_number, voice)

    # Get a nice filename from the chapter title
    ch_title = books_engine.get_chapter_title(book_id, chapter_number) or f"Chapter {chapter_number}"
    safe_title = ch_title.replace('"', '').replace('/', '-').replace('\\', '-')[:80]
    filename = f"{safe_title}.mp3"

    return FileResponse(
        path=str(audio_path),
        media_type="audio/mpeg",
        filename=filename,
        content_disposition_type="attachment"
    )

@app.post("/api/books/{book_id}/audio/generate-all")
async def generate_all_audio(book_id: str):
    """Generate audio for all chapters of a book (may take a while)"""
    if not books_engine or not books_engine.ready:
        raise HTTPException(status_code=503, detail="Service not ready")

    if book_id not in books_engine.books:
        raise HTTPException(status_code=404, detail=f"Book '{book_id}' not found")

    book = books_engine.books[book_id]
    results = []

    for ch_num in range(1, book.total_chapters + 1):
        if tts_engine.is_generated(book_id, ch_num):
            results.append({"chapter": ch_num, "status": "already_cached"})
            continue

        text = books_engine.get_chapter_text(book_id, ch_num)
        if not text:
            results.append({"chapter": ch_num, "status": "no_content"})
            continue

        title = books_engine.get_chapter_title(book_id, ch_num) or ""
        try:
            await tts_engine.generate_chapter_audio(text, book_id, ch_num, title)
            results.append({"chapter": ch_num, "status": "generated"})
        except Exception as e:
            results.append({"chapter": ch_num, "status": f"error: {str(e)}"})

    return {"book_id": book_id, "results": results}

# =============================================================================
# CHAT ENDPOINTS
# =============================================================================

@app.post("/api/chat")
async def chat_with_book(request: ChatRequest):
    if not chat_engine:
        raise HTTPException(status_code=500, detail="Chat engine is not initialized")
    
    response_text = chat_engine.chat(
        book_id=request.book_id,
        query=request.query,
        history=request.history,
        chapter_number=request.chapter_number,
        current_time=request.current_time,
        model_provider=request.model_provider,
        model_name=request.model_name
    )
    
    return {"reply": response_text}

@app.get("/api/chat/ollama/models")
def get_ollama_models():
    """Proxy request to remote Ollama server to avoid CORS issues on frontend."""
    import os
    ollama_base = os.getenv("OLLAMA_BASE_URL", "http://154.57.211.128:11434").rstrip('/')
    try:
        resp = requests.get(f"{ollama_base}/api/tags", timeout=5.0)
        resp.raise_for_status()
        data = resp.json()
        models = [m["name"] for m in data.get("models", [])]
        return {"models": models}
    except Exception as e:
        logger.error(f"Failed to fetch Ollama models: {e}")
        return {"models": []}

# =============================================================================
# RUN
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8001, reload=True)
