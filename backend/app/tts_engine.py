"""
TTS Engine - Text-to-Speech audio generation using edge-tts
Generates and caches MP3 audio files per chapter.
"""
import os
import re
import logging
import asyncio
import hashlib
import json
from pathlib import Path
from typing import Dict, Optional

import edge_tts
from mutagen.mp3 import MP3

logger = logging.getLogger(__name__)

AUDIO_DIR = Path("data/audio")
DEFAULT_VOICE = os.getenv("TTS_VOICE", "en-US-ChristopherNeural")
DEFAULT_RATE = os.getenv("TTS_RATE", "-5%")  # Slightly slower for narration


class TTSEngine:
    """Text-to-Speech engine using Microsoft Edge TTS"""

    def __init__(self, voice: str = DEFAULT_VOICE, rate: str = DEFAULT_RATE):
        self.voice = voice
        self.rate = rate
        self._generating: set = set()  # Track in-progress generations

    def _voice_slug(self, voice: Optional[str] = None) -> str:
        """Return a filesystem-safe slug for a voice name"""
        v = voice or self.voice
        # e.g. 'en-US-ChristopherNeural' → 'ChristopherNeural'
        return v.split('-', 2)[-1] if '-' in v else v

    def get_audio_path(self, book_id: str, chapter_number: int, voice: Optional[str] = None) -> Path:
        """Get the cached audio file path for a chapter (voice-keyed)"""
        slug = self._voice_slug(voice)
        return AUDIO_DIR / book_id / f"chapter_{chapter_number}_{slug}.mp3"

    def get_preliminary_audio_path(self, book_id: str, section_id: str, voice: Optional[str] = None) -> Path:
        """Get audio path for a preliminary section (voice-keyed)"""
        slug = self._voice_slug(voice)
        return AUDIO_DIR / book_id / f"preliminary_{section_id}_{slug}.mp3"

    def is_generated(self, book_id: str, chapter_number: int, content_text: Optional[str] = None, voice: Optional[str] = None) -> bool:
        """Check if audio has been generated for a chapter and content hash matches.
        
        If content_text is provided, validates that cached audio matches current content.
        If not provided, only checks if audio file exists (backward compatible).
        """
        path = self.get_audio_path(book_id, chapter_number, voice)
        
        # Check if audio file exists and has size
        if not (path.exists() and path.stat().st_size > 0):
            return False
        
        # If no content provided, just check file existence (backward compatible)
        if content_text is None:
            return True
        
        # Get metadata to check content hash
        metadata_path = path.with_suffix('.meta.json')
        if not metadata_path.exists():
            # No metadata means audio was generated before hash validation was implemented
            # Regenerate to get clean cache
            return False
        
        try:
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            
            current_hash = self._hash_content(content_text)
            return metadata.get('content_hash') == current_hash
        except Exception as e:
            logger.warning(f"Error reading metadata for {path}: {e}")
            return False

    def is_generating(self, book_id: str, chapter_number: int, voice: Optional[str] = None) -> bool:
        """Check if audio is currently being generated"""
        slug = self._voice_slug(voice)
        return f"{book_id}:{chapter_number}:{slug}" in self._generating

    def _hash_content(self, text: str) -> str:
        """Calculate MD5 hash of text content"""
        return hashlib.md5(text.encode('utf-8')).hexdigest()

    def _save_metadata(self, audio_path: Path, content_text: str, word_timings: Optional[list] = None) -> None:
        """Save metadata (content hash, generation time, word timings) alongside audio file"""
        metadata_path = audio_path.with_suffix('.meta.json')
        metadata = {
            'content_hash': self._hash_content(content_text),
            'version': '1.1',
            'word_timings': word_timings or []
        }
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f)
        logger.info(f"Saved metadata: {metadata_path} ({len(word_timings or [])} words)")

    async def generate_chapter_audio(self, text: str, book_id: str, chapter_number: int,
                                      chapter_title: str = "", voice: Optional[str] = None) -> Path:
        """Generate audio for a chapter and cache it. Uses override voice if provided."""
        active_voice = voice or self.voice
        slug = self._voice_slug(voice)
        gen_key = f"{book_id}:{chapter_number}:{slug}"

        if gen_key in self._generating:
            raise RuntimeError(f"Audio generation already in progress for chapter {chapter_number}")

        output_path = self.get_audio_path(book_id, chapter_number, voice)

        # Check if cached audio matches current content
        if self.is_generated(book_id, chapter_number, text, voice):
            logger.info(f"Audio already cached and content matches: {output_path}")
            return output_path

        self._generating.add(gen_key)
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Clean text for TTS
            cleaned = self._clean_text(text, chapter_title)

            logger.info(f"Generating audio for '{book_id}' chapter {chapter_number} "
                        f"({len(cleaned)} chars, voice={active_voice})")

            # Generate with edge-tts and capture word boundaries
            communicate = edge_tts.Communicate(
                cleaned,
                active_voice,
                rate=self.rate
            )
            
            word_timings = []
            with open(output_path, "wb") as f:
                async for event in communicate.stream():
                    if event["type"] == "audio":
                        f.write(event["data"])
                    elif event["type"] == "WordBoundary":
                        # offset and duration are in 100ns units
                        word_timings.append({
                            "word": event["text"],
                            "start_time": event["offset"] / 10**7,
                            "duration": event["duration"] / 10**7
                        })

            # If edge-tts didn't provide word boundaries, build fallback timings
            if not word_timings:
                word_timings = self._build_fallback_timings(output_path, cleaned)

            # Save metadata with content hash and word timings
            self._save_metadata(output_path, text, word_timings=word_timings)

            file_size = output_path.stat().st_size
            logger.info(f"Audio generated: {output_path} ({file_size / 1024:.1f} KB, {len(word_timings)} word timings)")

            return output_path

        except Exception as e:
            # Clean up partial file
            if output_path.exists():
                output_path.unlink()
            metadata_path = output_path.with_suffix('.meta.json')
            if metadata_path.exists():
                metadata_path.unlink()
            logger.error(f"TTS generation failed for chapter {chapter_number}: {e}")
            raise
        finally:
            self._generating.discard(gen_key)

    def _clean_text(self, text: str, chapter_title: str = "") -> str:
        """Clean raw book text for better TTS output"""
        # Rejoin hyphenated words split across lines (e.g. "se-\nductive" -> "seductive")
        text = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', text)

        # Remove standalone page numbers (e.g., "\n14\n" or "\n \n14")
        text = re.sub(r'\n\s*\d{1,3}\s*\n', '\n', text)
        text = re.sub(r'\n\s*\d{1,3}\s*$', '', text)

        # Remove excessive whitespace / newlines
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r'[ \t]{2,}', ' ', text)

        # Remove chapter header if it duplicates title at start
        if chapter_title:
            # Remove leading numbered chapter headers like "1\n\n..." or "3  HE WHO..."
            text = re.sub(r'^\d+\s*\n+', '', text)
            # Also remove an all-caps repetition of title at the very start
            escaped_title = re.escape(chapter_title)
            text = re.sub(rf'^{escaped_title}\.?\s*', '', text, flags=re.IGNORECASE)

        text = text.strip()

        # Do NOT prepend chapter_title — the content already has it.
        # Previously this caused the title to be spoken twice.

        return text

    def _build_fallback_timings(self, audio_path: Path, cleaned_text: str) -> list:
        """Build proportional word timings from text and audio duration.
        Used as fallback when edge-tts doesn't provide WordBoundary events."""
        try:
            audio = MP3(str(audio_path))
            duration = audio.info.length
        except Exception as e:
            logger.warning(f"Could not read MP3 duration: {e}")
            return []

        if not duration or duration <= 0:
            return []

        # Split into words
        import re as _re
        words = _re.split(r'\s+', cleaned_text.strip())
        words = [w for w in words if w]

        if not words:
            return []

        # Weight by character length for proportional timing
        total_chars = sum(len(w) for w in words)
        if total_chars == 0:
            return []

        timings = []
        cum_chars = 0
        for word in words:
            start_time = (cum_chars / total_chars) * duration
            word_duration = (len(word) / total_chars) * duration
            timings.append({
                "word": word,
                "start_time": round(start_time, 3),
                "duration": round(word_duration, 3)
            })
            cum_chars += len(word)

        logger.info(f"Built fallback word timings: {len(timings)} words over {duration:.1f}s")
        return timings

    def get_all_status(self, book_id: str, total_chapters: int, voice: Optional[str] = None) -> Dict[int, str]:
        """Get generation status for all chapters of a book (file existence only, no content validation)"""
        status = {}
        for ch in range(1, total_chapters + 1):
            if self.is_generating(book_id, ch, voice):
                status[ch] = "generating"
            elif self.is_generated(book_id, ch, content_text=None, voice=voice):
                status[ch] = "ready"
            else:
                status[ch] = "not_generated"
        return status

    def get_word_timings(self, book_id: str, chapter_number: int, voice: Optional[str] = None) -> list:
        """Get word timings from cached metadata"""
        path = self.get_audio_path(book_id, chapter_number, voice)
        metadata_path = path.with_suffix('.meta.json')
        if not metadata_path.exists():
            return []
        try:
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            return metadata.get('word_timings', [])
        except Exception as e:
            logger.warning(f"Error reading timings for {path}: {e}")
            return []

    def delete_audio(self, book_id: str, chapter_number: int, voice: Optional[str] = None) -> bool:
        """Delete cached audio and metadata for a specific voice (or all voices if voice=None)"""
        if voice is None:
            # Delete all voice variants for this chapter
            book_dir = AUDIO_DIR / book_id
            count = 0
            if book_dir.exists():
                for f in book_dir.glob(f"chapter_{chapter_number}_*.mp3"):
                    f.unlink(); count += 1
                for f in book_dir.glob(f"chapter_{chapter_number}_*.meta.json"):
                    f.unlink()
            return count > 0
        path = self.get_audio_path(book_id, chapter_number, voice)
        metadata_path = path.with_suffix('.meta.json')
        
        deleted = False
        if path.exists():
            path.unlink()
            deleted = True
        if metadata_path.exists():
            metadata_path.unlink()
        
        return deleted

    def delete_all_audio(self, book_id: str) -> int:
        """Delete all cached audio and metadata for a book"""
        book_dir = AUDIO_DIR / book_id
        if not book_dir.exists():
            return 0
        count = 0
        for f in book_dir.glob("*.mp3"):
            f.unlink()
            count += 1
        for f in book_dir.glob("*.meta.json"):
            f.unlink()
        return count
