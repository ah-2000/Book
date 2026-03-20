'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Loader2,
  BookOpen,
  ChevronDown,
  ChevronRight,
  BookMarked,
  User,
  CheckCircle2,
  AlertCircle,
  Play,
  Pause,
  SkipForward,
  SkipBack,
  Headphones,
  List,
  Download,
  Mic,
} from 'lucide-react';
import {
  checkHealth,
  getBooks,
  getBookDetails,
  getVoices,
  getChapterAudioUrl,
  getChapterAudioDownloadUrl,
  getAudioStatus,
  generateChapterAudio,
  type BookInfo,
  type BookDetails,
  type AudioStatus,
  type VoiceInfo,
} from '@/lib/api';

type ViewType = 'bookList' | 'audiobook';

export default function Home() {
  // Core state
  const [isOnline, setIsOnline] = useState<boolean | null>(null);
  const [books, setBooks] = useState<BookInfo[]>([]);
  const [selectedBook, setSelectedBook] = useState<BookDetails | null>(null);
  const [view, setView] = useState<ViewType>('bookList');
  const [expandedPart, setExpandedPart] = useState<number | null>(null);
  const [totalBooks, setTotalBooks] = useState(0);

  // Audio state
  const [audioStatus, setAudioStatus] = useState<AudioStatus | null>(null);
  const [currentChapter, setCurrentChapter] = useState<number | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [duration, setDuration] = useState(0);
  const [currentTime, setCurrentTime] = useState(0);
  const [generatingChapter, setGeneratingChapter] = useState<number | null>(null);
  const [audioLoading, setAudioLoading] = useState(false);

  // Voice state
  const [voices, setVoices] = useState<VoiceInfo[]>([]);
  const [selectedVoice, setSelectedVoice] = useState<string>('');

  const audioRef = useRef<HTMLAudioElement>(null);
  const progressRef = useRef<HTMLDivElement>(null);

  // Refs for stable access inside audio event handlers
  const currentChapterRef = useRef(currentChapter);
  const selectedBookRef = useRef(selectedBook);
  const audioStatusRef = useRef(audioStatus);
  const selectedVoiceRef = useRef(selectedVoice);
  useEffect(() => { currentChapterRef.current = currentChapter; }, [currentChapter]);
  useEffect(() => { selectedBookRef.current = selectedBook; }, [selectedBook]);
  useEffect(() => { audioStatusRef.current = audioStatus; }, [audioStatus]);
  useEffect(() => { selectedVoiceRef.current = selectedVoice; }, [selectedVoice]);

  // ─── Health check ───────────────────────────────────────────────
  useEffect(() => {
    const check = async () => {
      try {
        const h = await checkHealth();
        setIsOnline(h.status === 'ready');
        setTotalBooks(h.total_books || 0);
      } catch {
        setIsOnline(false);
      }
    };
    check();
    const i = setInterval(check, 30000);
    return () => clearInterval(i);
  }, []);

  // ─── Load books ─────────────────────────────────────────────────
  useEffect(() => {
    getBooks().then(setBooks).catch(console.error);
  }, []);

  // ─── Load voices ────────────────────────────────────────────────
  useEffect(() => {
    getVoices().then((vs) => {
      setVoices(vs);
      const def = vs.find((v) => v.is_default);
      if (def) setSelectedVoice(def.id);
    }).catch(console.error);
  }, []);

  // ─── Load audio status when book selected ───────────────────────
  useEffect(() => {
    if (!selectedBook) return;
    const load = async () => {
      try {
        const s = await getAudioStatus(selectedBook.book_id, selectedVoice || undefined);
        setAudioStatus(s);
      } catch (e) {
        console.error(e);
      }
    };
    load();
    const i = setInterval(load, 10000);
    return () => clearInterval(i);
  }, [selectedBook, selectedVoice]);

  // ─── Audio element event listeners (registered once) ────────────
  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;

    const onTimeUpdate = () => setCurrentTime(audio.currentTime);
    const onDurationChange = () =>
      setDuration(audio.duration && isFinite(audio.duration) ? audio.duration : 0);
    const onPlay = () => {
      setIsPlaying(true);
      setAudioLoading(false);
    };
    const onPause = () => setIsPlaying(false);
    const onCanPlay = () => setAudioLoading(false);
    const onWaiting = () => setAudioLoading(true);
    const onError = () => {
      setAudioLoading(false);
      setIsPlaying(false);
    };
    const onEnded = () => {
      setIsPlaying(false);
      // Auto-play next chapter
      const ch = currentChapterRef.current;
      const book = selectedBookRef.current;
      const voice = selectedVoiceRef.current || undefined;
      if (ch !== null && book) {
        const nums = book.parts
          .flatMap((p) => p.chapters.map((c) => c.chapter_number))
          .sort((a, b) => a - b);
        const idx = nums.indexOf(ch);
        if (idx >= 0 && idx < nums.length - 1) {
          const nextCh = nums[idx + 1];
          // The GET endpoint generates on-demand if not cached
          setTimeout(() => {
            const url = getChapterAudioUrl(book.book_id, nextCh, voice);
            setCurrentChapter(nextCh);
            setAudioLoading(true);
            setCurrentTime(0);
            setDuration(0);
            if (audioRef.current) {
              audioRef.current.src = url;
              audioRef.current.load();
              audioRef.current.play().catch(console.error);
            }
          }, 300);
        }
      }
    };

    audio.addEventListener('timeupdate', onTimeUpdate);
    audio.addEventListener('durationchange', onDurationChange);
    audio.addEventListener('play', onPlay);
    audio.addEventListener('pause', onPause);
    audio.addEventListener('canplay', onCanPlay);
    audio.addEventListener('waiting', onWaiting);
    audio.addEventListener('error', onError);
    audio.addEventListener('ended', onEnded);

    return () => {
      audio.removeEventListener('timeupdate', onTimeUpdate);
      audio.removeEventListener('durationchange', onDurationChange);
      audio.removeEventListener('play', onPlay);
      audio.removeEventListener('pause', onPause);
      audio.removeEventListener('canplay', onCanPlay);
      audio.removeEventListener('waiting', onWaiting);
      audio.removeEventListener('error', onError);
      audio.removeEventListener('ended', onEnded);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ─── Helpers ────────────────────────────────────────────────────
  const getAllChapterNumbers = useCallback((): number[] => {
    if (!selectedBook) return [];
    return selectedBook.parts
      .flatMap((p) => p.chapters.map((c) => c.chapter_number))
      .sort((a, b) => a - b);
  }, [selectedBook]);

  const getChapterTitle = useCallback(
    (num: number): string => {
      if (!selectedBook) return '';
      for (const p of selectedBook.parts) {
        const ch = p.chapters.find((c) => c.chapter_number === num);
        if (ch) return ch.chapter_title;
      }
      return `Chapter ${num}`;
    },
    [selectedBook]
  );

  const getPartForChapter = useCallback(
    (num: number): string => {
      if (!selectedBook) return '';
      for (const p of selectedBook.parts) {
        if (p.chapters.some((c) => c.chapter_number === num))
          return `Part ${p.part_number}: ${p.part_title}`;
      }
      return '';
    },
    [selectedBook]
  );

  const formatTime = (s: number): string => {
    if (!isFinite(s) || s < 0) return '0:00';
    const m = Math.floor(s / 60);
    const sec = Math.floor(s % 60);
    return `${m}:${sec.toString().padStart(2, '0')}`;
  };

  // ─── Playback ───────────────────────────────────────────────────
  const playChapter = async (chapterNumber: number) => {
    if (!selectedBook) return;

    // Toggle pause if clicking currently playing chapter
    if (currentChapter === chapterNumber && audioRef.current) {
      if (isPlaying) {
        audioRef.current.pause();
      } else {
        audioRef.current.play().catch(console.error);
      }
      return;
    }

    const voice = selectedVoice || undefined;

    // Generate audio if not ready
    const chStatus = audioStatus?.chapters[String(chapterNumber)];
    if (chStatus !== 'ready') {
      setGeneratingChapter(chapterNumber);
      try {
        await generateChapterAudio(selectedBook.book_id, chapterNumber, voice);
        const newStatus = await getAudioStatus(selectedBook.book_id, voice);
        setAudioStatus(newStatus);
      } catch (error) {
        console.error('Failed to generate audio:', error);
        setGeneratingChapter(null);
        return;
      }
      setGeneratingChapter(null);
    }

    // Play
    const url = getChapterAudioUrl(selectedBook.book_id, chapterNumber, voice);
    setCurrentChapter(chapterNumber);
    setAudioLoading(true);
    setCurrentTime(0);
    setDuration(0);

    if (audioRef.current) {
      audioRef.current.src = url;
      audioRef.current.load();
      audioRef.current.play().catch(console.error);
    }
  };

  const togglePlayPause = () => {
    if (!audioRef.current || currentChapter === null) return;
    if (isPlaying) audioRef.current.pause();
    else audioRef.current.play().catch(console.error);
  };

  const playNext = () => {
    if (currentChapter === null) return;
    const chs = getAllChapterNumbers();
    const idx = chs.indexOf(currentChapter);
    if (idx < chs.length - 1) playChapter(chs[idx + 1]);
  };

  const playPrev = () => {
    if (currentChapter === null) return;
    // If >3s into track, restart instead
    if (currentTime > 3 && audioRef.current) {
      audioRef.current.currentTime = 0;
      return;
    }
    const chs = getAllChapterNumbers();
    const idx = chs.indexOf(currentChapter);
    if (idx > 0) playChapter(chs[idx - 1]);
  };

  const downloadChapter = async (chapterNumber: number, e: React.MouseEvent) => {
    e.stopPropagation(); // Don't trigger play
    if (!selectedBook) return;

    const voice = selectedVoice || undefined;

    // Generate audio first if not ready
    const chStatus = audioStatus?.chapters[String(chapterNumber)];
    if (chStatus !== 'ready') {
      setGeneratingChapter(chapterNumber);
      try {
        await generateChapterAudio(selectedBook.book_id, chapterNumber, voice);
        const newStatus = await getAudioStatus(selectedBook.book_id, voice);
        setAudioStatus(newStatus);
      } catch (error) {
        console.error('Failed to generate audio:', error);
        setGeneratingChapter(null);
        return;
      }
      setGeneratingChapter(null);
    }

    // Trigger download
    const url = getChapterAudioDownloadUrl(selectedBook.book_id, chapterNumber, voice);
    const a = document.createElement('a');
    a.href = url;
    a.download = '';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  const handleProgressClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!progressRef.current || !audioRef.current || !duration) return;
    const rect = progressRef.current.getBoundingClientRect();
    const pct = (e.clientX - rect.left) / rect.width;
    audioRef.current.currentTime = Math.max(0, Math.min(pct, 1)) * duration;
  };

  const handleSelectBook = async (bookId: string) => {
    try {
      const details = await getBookDetails(bookId);
      setSelectedBook(details);
      setView('audiobook');
      setExpandedPart(details.parts.length > 0 ? details.parts[0].part_number : null);
    } catch (e) {
      console.error(e);
    }
  };

  const handleBackToLibrary = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.src = '';
    }
    setSelectedBook(null);
    setCurrentChapter(null);
    setIsPlaying(false);
    setAudioStatus(null);
    setView('bookList');
  };

  const handleVoiceChange = (voiceId: string) => {
    setSelectedVoice(voiceId);
    // Stop current playback — new voice = new audio files
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.src = '';
    }
    setCurrentChapter(null);
    setIsPlaying(false);
    setCurrentTime(0);
    setDuration(0);
    // audioStatus will reload automatically via the useEffect dependency on selectedVoice
  };

  // ════════════════════════════════════════════════════════════════
  // RENDER: Book List
  // ════════════════════════════════════════════════════════════════
  const renderBookList = () => (
    <div className="flex flex-col h-full">
      <div className="p-6 border-b border-gray-200">
        <h2 className="text-2xl font-bold text-gray-800 flex items-center gap-2">
          <Headphones className="w-7 h-7 text-purple-600" />
          Audiobook Library
        </h2>
        <p className="text-gray-600 mt-1">Select a book to listen</p>
      </div>

      <div className="flex-1 overflow-y-auto p-6">
        {books.length === 0 ? (
          <div className="text-center py-12 text-gray-500">
            <BookOpen className="w-16 h-16 mx-auto mb-4 opacity-50" />
            <p>No books available</p>
          </div>
        ) : (
          <div className="grid gap-4">
            {books.map((book) => (
              <div
                key={book.book_id}
                onClick={() => handleSelectBook(book.book_id)}
                className="bg-white rounded-xl shadow-md hover:shadow-lg transition-all cursor-pointer p-6 border border-gray-100 hover:border-purple-300"
              >
                <div className="flex items-start gap-4">
                  <div className="bg-purple-100 p-3 rounded-lg">
                    <BookMarked className="w-8 h-8 text-purple-600" />
                  </div>
                  <div className="flex-1">
                    <h3 className="text-lg font-semibold text-gray-800">{book.title}</h3>
                    <p className="text-sm text-gray-600 flex items-center gap-1 mt-1">
                      <User className="w-4 h-4" />
                      {book.author}
                    </p>
                    <p className="text-sm text-gray-500 mt-2 line-clamp-2">{book.description}</p>
                    <div className="flex items-center gap-4 mt-3 text-sm text-gray-500">
                      <span className="flex items-center gap-1">
                        <List className="w-4 h-4" />
                        {book.total_chapters} Chapters
                      </span>
                      <span className="flex items-center gap-1">
                        <Headphones className="w-4 h-4" />
                        Audiobook
                      </span>
                    </div>
                  </div>
                  <ChevronRight className="w-5 h-5 text-gray-400 mt-2" />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );

  // ════════════════════════════════════════════════════════════════
  // RENDER: Audiobook View
  // ════════════════════════════════════════════════════════════════
  const renderAudiobook = () => {
    if (!selectedBook) return null;
    const parts = selectedBook.parts || [];

    return (
      <div className="flex flex-col h-full">
        {/* Book Header */}
        <div className="p-6 border-b border-gray-200 bg-gradient-to-r from-purple-50 to-indigo-50">
          <button
            onClick={handleBackToLibrary}
            className="text-sm text-purple-600 hover:text-purple-800 mb-3 flex items-center gap-1"
          >
            ← Back to Library
          </button>
          <div className="flex items-start gap-4">
            <div className="bg-purple-100 p-4 rounded-xl">
              <Headphones className="w-10 h-10 text-purple-600" />
            </div>
            <div className="flex-1">
              <h2 className="text-2xl font-bold text-gray-800">{selectedBook.title}</h2>
              <p className="text-gray-600 flex items-center gap-1 mt-1">
                <User className="w-4 h-4" />
                {selectedBook.author}
              </p>
              <div className="flex items-center gap-4 mt-2 text-sm text-gray-500">
                <span>{selectedBook.total_parts} Parts</span>
                <span>•</span>
                <span>{selectedBook.total_chapters} Chapters</span>
                {audioStatus && (
                  <>
                    <span>•</span>
                    <span className="text-green-600">
                      {Object.values(audioStatus.chapters).filter((s) => s === 'ready').length} audio ready
                    </span>
                  </>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Parts & Chapters */}
        <div className={`flex-1 overflow-y-auto p-6 ${currentChapter !== null ? 'pb-28' : ''}`}>
          {parts.map((part) => (
            <div key={part.part_number} className="mb-4">
              {/* Part Header */}
              <button
                onClick={() =>
                  setExpandedPart(expandedPart === part.part_number ? null : part.part_number)
                }
                className="w-full flex items-center justify-between p-4 bg-white rounded-xl border border-gray-200 hover:border-purple-300 transition-colors"
              >
                <div className="flex items-center gap-3">
                  <div className="bg-purple-600 text-white w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold">
                    {part.part_number}
                  </div>
                  <div className="text-left">
                    <h4 className="font-semibold text-gray-800">Part {part.part_number}</h4>
                    <p className="text-sm text-gray-500">{part.part_title}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-gray-400">{part.chapters.length} chapters</span>
                  {expandedPart === part.part_number ? (
                    <ChevronDown className="w-5 h-5 text-gray-400" />
                  ) : (
                    <ChevronRight className="w-5 h-5 text-gray-400" />
                  )}
                </div>
              </button>

              {/* Chapter List */}
              {expandedPart === part.part_number && (
                <div className="mt-2 ml-4 space-y-1">
                  {part.chapters.map((chapter) => {
                    const status = audioStatus?.chapters[String(chapter.chapter_number)];
                    const isCurrentlyPlaying =
                      currentChapter === chapter.chapter_number && isPlaying;
                    const isCurrentChapter = currentChapter === chapter.chapter_number;
                    const isGen = generatingChapter === chapter.chapter_number;

                    return (
                      <div
                        key={chapter.chapter_number}
                        className={`flex items-center gap-3 p-3 rounded-lg transition-all cursor-pointer group ${
                          isCurrentChapter
                            ? 'bg-purple-100 border border-purple-300'
                            : 'bg-white border border-gray-100 hover:border-purple-200 hover:bg-purple-50'
                        }`}
                        onClick={() => !isGen && playChapter(chapter.chapter_number)}
                      >
                        {/* Play Button */}
                        <div
                          className={`w-10 h-10 rounded-full flex items-center justify-center shrink-0 transition-colors ${
                            isCurrentChapter
                              ? 'bg-purple-600 text-white'
                              : 'bg-gray-100 text-gray-500 group-hover:bg-purple-500 group-hover:text-white'
                          }`}
                        >
                          {isGen ? (
                            <Loader2 className="w-5 h-5 animate-spin" />
                          ) : isCurrentlyPlaying ? (
                            <Pause className="w-5 h-5" />
                          ) : audioLoading && isCurrentChapter ? (
                            <Loader2 className="w-5 h-5 animate-spin" />
                          ) : (
                            <Play className="w-5 h-5 ml-0.5" />
                          )}
                        </div>

                        {/* Chapter Info */}
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <span
                              className={`text-xs font-medium px-2 py-0.5 rounded ${
                                isCurrentChapter
                                  ? 'bg-purple-200 text-purple-800'
                                  : 'bg-gray-100 text-gray-600'
                              }`}
                            >
                              {chapter.chapter_number}
                            </span>
                            <h5
                              className={`text-sm font-medium truncate ${
                                isCurrentChapter ? 'text-purple-800' : 'text-gray-800'
                              }`}
                            >
                              {chapter.chapter_title}
                            </h5>
                          </div>
                          {chapter.principle && (
                            <p className="text-xs text-gray-500 mt-0.5 truncate italic">
                              &ldquo;{chapter.principle}&rdquo;
                            </p>
                          )}
                          {isGen && (
                            <p className="text-xs text-purple-600 mt-1 animate-pulse">
                              Generating audio...
                            </p>
                          )}
                        </div>

                        {/* Download + Status */}
                        <div className="flex items-center gap-2 shrink-0">
                          {/* Download Button */}
                          <button
                            onClick={(e) => downloadChapter(chapter.chapter_number, e)}
                            className={`p-1.5 rounded-full transition-colors ${
                              isGen
                                ? 'opacity-30 cursor-not-allowed'
                                : 'hover:bg-gray-200 text-gray-400 hover:text-purple-600'
                            }`}
                            title="Download audio"
                            disabled={isGen}
                          >
                            <Download className="w-4 h-4" />
                          </button>
                          {/* Status Indicator */}
                          {status === 'ready' ? (
                            <CheckCircle2 className="w-4 h-4 text-green-500" />
                          ) : status === 'generating' ? (
                            <Loader2 className="w-4 h-4 text-purple-500 animate-spin" />
                          ) : (
                            <div className="w-4 h-4 rounded-full border-2 border-gray-300" />
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    );
  };

  // ════════════════════════════════════════════════════════════════
  // RENDER: Bottom Audio Player Bar
  // ════════════════════════════════════════════════════════════════
  const renderPlayerBar = () => {
    if (currentChapter === null || !selectedBook) return null;

    const chapters = getAllChapterNumbers();
    const currentIdx = chapters.indexOf(currentChapter);
    const hasPrev = currentIdx > 0 || currentTime > 3;
    const hasNext = currentIdx < chapters.length - 1;

    return (
      <div className="fixed bottom-0 left-0 right-0 bg-gray-900 text-white border-t border-gray-700 z-50">
        {/* Progress Bar */}
        <div
          ref={progressRef}
          onClick={handleProgressClick}
          className="w-full h-1.5 bg-gray-700 cursor-pointer group"
        >
          <div
            className="h-full bg-purple-500 group-hover:bg-purple-400 transition-colors relative"
            style={{ width: duration ? `${(currentTime / duration) * 100}%` : '0%' }}
          >
            <div className="absolute right-0 top-1/2 -translate-y-1/2 w-3 h-3 bg-white rounded-full opacity-0 group-hover:opacity-100 transition-opacity shadow-md" />
          </div>
        </div>

        <div className="flex items-center justify-between px-4 py-3 max-w-5xl mx-auto">
          {/* Chapter Info */}
          <div className="flex items-center gap-3 min-w-0 flex-1">
            <div className="bg-purple-600 p-2 rounded-lg shrink-0">
              <Headphones className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-medium truncate">
                Chapter {currentChapter}: {getChapterTitle(currentChapter)}
              </p>
              <p className="text-xs text-gray-400 truncate">
                {getPartForChapter(currentChapter)}
              </p>
            </div>
          </div>

          {/* Controls */}
          <div className="flex items-center gap-2 mx-4">
            <button
              onClick={playPrev}
              disabled={!hasPrev}
              className="p-2 hover:bg-gray-800 rounded-full disabled:opacity-30 transition-colors"
            >
              <SkipBack className="w-5 h-5" />
            </button>
            <button
              onClick={togglePlayPause}
              className="p-3 bg-white text-gray-900 rounded-full hover:bg-gray-200 transition-colors"
            >
              {audioLoading ? (
                <Loader2 className="w-6 h-6 animate-spin" />
              ) : isPlaying ? (
                <Pause className="w-6 h-6" />
              ) : (
                <Play className="w-6 h-6 ml-0.5" />
              )}
            </button>
            <button
              onClick={playNext}
              disabled={!hasNext}
              className="p-2 hover:bg-gray-800 rounded-full disabled:opacity-30 transition-colors"
            >
              <SkipForward className="w-5 h-5" />
            </button>
          </div>

          {/* Time + Download */}
          <div className="flex items-center gap-3 shrink-0">
            <div className="text-xs text-gray-400 min-w-[100px] text-right">
              {formatTime(currentTime)} / {formatTime(duration)}
            </div>
            {selectedVoice && (
              <div className="hidden sm:flex items-center gap-1 text-xs text-gray-500 bg-gray-800 px-2 py-1 rounded-full">
                <Mic className="w-3 h-3" />
                <span>{voices.find((v) => v.id === selectedVoice)?.name ?? ''}</span>
              </div>
            )}
            <button
              onClick={(e) => downloadChapter(currentChapter!, e)}
              className="p-2 hover:bg-gray-800 rounded-full transition-colors text-gray-400 hover:text-white"
              title="Download this chapter"
            >
              <Download className="w-5 h-5" />
            </button>
          </div>
        </div>
      </div>
    );
  };

  // ════════════════════════════════════════════════════════════════
  // MAIN RENDER
  // ════════════════════════════════════════════════════════════════
  return (
    <div className="flex flex-col h-screen bg-gray-50">
      {/* Hidden audio element */}
      <audio ref={audioRef} preload="auto" />

      {/* Header */}
      <header className="bg-white border-b border-gray-200 px-4 py-3 shrink-0">
        <div className="flex items-center justify-between max-w-5xl mx-auto w-full">
          <div className="flex items-center gap-2">
            <Headphones className="w-5 h-5 text-purple-600" />
            <span className="font-semibold text-gray-800">Audiobook Player</span>
          </div>
          <div className="flex items-center gap-3">
            {/* Voice Selector */}
            {voices.length > 0 && (
              <div className="flex items-center gap-1.5">
                <Mic className="w-4 h-4 text-purple-500 shrink-0" />
                <select
                  value={selectedVoice}
                  onChange={(e) => handleVoiceChange(e.target.value)}
                  className="text-sm border border-gray-200 rounded-lg px-2 py-1 bg-white text-gray-700 focus:outline-none focus:border-purple-400 focus:ring-1 focus:ring-purple-400 cursor-pointer"
                >
                  {['American', 'British', 'Australian'].map((accent) => {
                    const group = voices.filter((v) => v.accent === accent);
                    if (!group.length) return null;
                    return (
                      <optgroup key={accent} label={`🇺🇸 ${accent === 'American' ? '🇺🇸' : accent === 'British' ? '🇬🇧' : '🇦🇺'} ${accent}`}>
                        {group.map((v) => (
                          <option key={v.id} value={v.id}>
                            {v.name} ({v.gender})
                          </option>
                        ))}
                      </optgroup>
                    );
                  })}
                </select>
              </div>
            )}
            {isOnline === null ? (
              <div className="flex items-center gap-2 text-sm text-gray-500">
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Connecting...</span>
              </div>
            ) : isOnline ? (
              <div className="flex items-center gap-2 text-sm text-green-600">
                <CheckCircle2 className="w-4 h-4" />
                <span>Online</span>
              </div>
            ) : (
              <div className="flex items-center gap-2 text-sm text-red-600">
                <AlertCircle className="w-4 h-4" />
                <span>Offline</span>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Content */}
      <div className="flex-1 overflow-hidden max-w-5xl mx-auto w-full">
        {view === 'bookList' && renderBookList()}
        {view === 'audiobook' && renderAudiobook()}
      </div>

      {/* Audio Player Bar */}
      {renderPlayerBar()}
    </div>
  );
}
