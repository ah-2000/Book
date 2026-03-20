'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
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
  BookText,
  Bot,
  Send,
  X,
  MessageSquare,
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
  getChapterText,
  type BookInfo,
  type BookDetails,
  type AudioStatus,
  type VoiceInfo,
  chatWithBook,
  getOllamaModels,
  type ChatMessage,
} from '@/lib/api';

type ViewType = 'bookList' | 'audiobook';
type PlayMode = 'listen' | 'read+listen';

// Word timings are now provided by the backend.

// ─────────────────────────────────────────────────────────────────────────────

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

  // Read+Listen state
  const [playMode, setPlayMode] = useState<PlayMode>('listen');
  const [chapterText, setChapterText] = useState<string>('');
  const [chapterTextLoading, setChapterTextLoading] = useState(false);
  const [wordTimings, setWordTimings] = useState<{ word: string; start_time: number; duration: number }[]>([]);
  const [activeWordIdx, setActiveWordIdx] = useState<number>(-1);

  // Progress tracking: { chapterNumber -> percentage 0-100 }
  const [chaptersProgress, setChaptersProgress] = useState<Record<number, number>>({});
  // Overall progress per book: { bookId -> percentage 0-100 }
  const [allBooksProgress, setAllBooksProgress] = useState<Record<string, number>>({});

  const audioRef = useRef<HTMLAudioElement>(null);
  const progressRef = useRef<HTMLDivElement>(null);
  const textPanelRef = useRef<HTMLDivElement>(null);
  const activeWordRef = useRef<HTMLSpanElement | null>(null);
  const rafRef = useRef<number | null>(null);
  const chatScrollRef = useRef<HTMLDivElement>(null);

  // Chat state
  const [isChatOpen, setIsChatOpen] = useState(false);
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [isChatLoading, setIsChatLoading] = useState(false);
  const [selectedModel, setSelectedModel] = useState('openai');
  const [ollamaModels, setOllamaModels] = useState<string[]>([]);
  const [selectedOllamaModel, setSelectedOllamaModel] = useState<string>('');

  // Refs for stable access inside audio event handlers
  const currentChapterRef = useRef(currentChapter);
  const selectedBookRef = useRef(selectedBook);
  const audioStatusRef = useRef(audioStatus);
  const selectedVoiceRef = useRef(selectedVoice);
  const wordTimingsRef = useRef(wordTimings);
  const playModeRef = useRef(playMode);
  const chaptersProgressRef = useRef(chaptersProgress);
  useEffect(() => { currentChapterRef.current = currentChapter; }, [currentChapter]);
  useEffect(() => { selectedBookRef.current = selectedBook; }, [selectedBook]);
  useEffect(() => { audioStatusRef.current = audioStatus; }, [audioStatus]);
  useEffect(() => { selectedVoiceRef.current = selectedVoice; }, [selectedVoice]);
  useEffect(() => { wordTimingsRef.current = wordTimings; }, [wordTimings]);
  useEffect(() => { playModeRef.current = playMode; }, [playMode]);
  useEffect(() => { chaptersProgressRef.current = chaptersProgress; }, [chaptersProgress]);

  // Fetch Ollama models when 'ollama' is selected
  useEffect(() => {
    if (selectedModel === 'ollama' && ollamaModels.length === 0) {
      getOllamaModels()
        .then((res) => {
          setOllamaModels(res.models);
          if (res.models.length > 0 && !selectedOllamaModel) {
            setSelectedOllamaModel(res.models[0]);
          }
        })
        .catch((err) => console.error('Failed to fetch Ollama models:', err));
    }
  }, [selectedModel, ollamaModels.length, selectedOllamaModel]);

  // ─── Load progress from localStorage when a book is selected ─────────────────
  useEffect(() => {
    if (!selectedBook) return;
    try {
      const saved = localStorage.getItem(`audiobook_progress_${selectedBook.book_id}`);
      if (saved) {
        setChaptersProgress(JSON.parse(saved));
      } else {
        setChaptersProgress({});
      }
    } catch {
      setChaptersProgress({});
    }
  }, [selectedBook?.book_id]);

  // ─── Load Chat History from localStorage ─────────────────────────────────────
  useEffect(() => {
    if (!selectedBook) return;
    try {
      const saved = localStorage.getItem(`chat_history_${selectedBook.book_id}`);
      if (saved) {
        setChatHistory(JSON.parse(saved));
      } else {
        setChatHistory([]);
      }
    } catch {
      setChatHistory([]);
    }
  }, [selectedBook?.book_id]);

  // ─── Save Chat History to localStorage ───────────────────────────────────────
  useEffect(() => {
    if (!selectedBook) return;
    try {
      localStorage.setItem(`chat_history_${selectedBook.book_id}`, JSON.stringify(chatHistory));
    } catch (e) {
      console.error("Failed to save chat history", e);
    }
  }, [chatHistory, selectedBook?.book_id]);

  // ─── Load overall progress for all books ─────────────────────────────────────
  useEffect(() => {
    if (view !== 'bookList' || books.length === 0) return;
    
    const newProgress: Record<string, number> = {};
    books.forEach(book => {
      try {
        const saved = localStorage.getItem(`audiobook_progress_${book.book_id}`);
        if (saved) {
          const chProgress = JSON.parse(saved) as Record<number, number>;
          const totalPct = Object.values(chProgress).reduce((acc, val) => acc + val, 0);
          const overallPct = book.total_chapters > 0 ? Math.round(totalPct / book.total_chapters) : 0;
          newProgress[book.book_id] = Math.min(overallPct, 100);
        } else {
          newProgress[book.book_id] = 0;
        }
      } catch {
        newProgress[book.book_id] = 0;
      }
    });
    setAllBooksProgress(newProgress);
  }, [view, books]);


  // ─── Health check ────────────────────────────────────────────────────────────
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

  // ─── Load books ──────────────────────────────────────────────────────────────
  useEffect(() => {
    getBooks().then(setBooks).catch(console.error);
  }, []);

  // ─── Load voices ─────────────────────────────────────────────────────────────
  useEffect(() => {
    getVoices().then((vs) => {
      setVoices(vs);
      const def = vs.find((v) => v.is_default);
      if (def) setSelectedVoice(def.id);
    }).catch(console.error);
  }, []);

  // ─── Load audio status when book selected ────────────────────────────────────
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

  // ─── Word timings are now loaded directly from the API ────────────────────────

  // ─── requestAnimationFrame loop for word highlighting ────────────────────────
  useEffect(() => {
    if (playMode !== 'read+listen') {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
      setActiveWordIdx(-1);
      return;
    }

    const tick = () => {
      const audio = audioRef.current;
      const timings = wordTimingsRef.current;
      if (audio && timings.length > 0) {
        const t = audio.currentTime;
        // Search word that is currently being spoken
        const idx = timings.findIndex(w => t >= w.start_time && t <= w.start_time + w.duration + 0.1);
        if (idx !== -1) {
          setActiveWordIdx(idx);
        } else {
          // Fallback: find last word that has started
          let lo = 0, hi = timings.length - 1, foundIdx = -1;
          while (lo <= hi) {
            const mid = (lo + hi) >> 1;
            if (timings[mid].start_time <= t) { foundIdx = mid; lo = mid + 1; }
            else { hi = mid - 1; }
          }
          setActiveWordIdx(foundIdx);
        }
      }
      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);
    return () => { if (rafRef.current !== null) cancelAnimationFrame(rafRef.current); };
  }, [playMode]);

  // ─── Auto-scroll active word into view ───────────────────────────────────────
  useEffect(() => {
    if (activeWordRef.current && textPanelRef.current) {
      activeWordRef.current.scrollIntoView({
        behavior: 'smooth',
        block: 'center',
      });
    }
  }, [activeWordIdx]);

  // ─── Audio element event listeners ───────────────────────────────────────────
  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;

    // Helper to save progress to localStorage
    const saveProgress = (ch: number, time: number, dur: number) => {
      const book = selectedBookRef.current;
      if (!book || !dur) return;
      const pct = Math.round(Math.min((time / dur) * 100, 100));
      const newProgress = { ...chaptersProgressRef.current, [ch]: pct };
      chaptersProgressRef.current = newProgress;
      setChaptersProgress(newProgress);
      try {
        localStorage.setItem(`audiobook_progress_${book.book_id}`, JSON.stringify(newProgress));
      } catch { /* ignore */ }
    };

    let lastSaveTime = 0;
    const onTimeUpdate = () => {
      setCurrentTime(audio.currentTime);
      const ch = currentChapterRef.current;
      // Save to localStorage every 5 seconds
      if (ch !== null && audio.duration && Date.now() - lastSaveTime > 5000) {
        saveProgress(ch, audio.currentTime, audio.duration);
        lastSaveTime = Date.now();
      }
    };
    const onDurationChange = () =>
      setDuration(audio.duration && isFinite(audio.duration) ? audio.duration : 0);
    const onPlay = () => { setIsPlaying(true); setAudioLoading(false); };
    const onPause = () => {
      setIsPlaying(false);
      const ch = currentChapterRef.current;
      if (ch !== null && audio.duration) saveProgress(ch, audio.currentTime, audio.duration);
    };
    const onCanPlay = () => setAudioLoading(false);
    const onWaiting = () => setAudioLoading(true);
    const onError = () => { setAudioLoading(false); setIsPlaying(false); };
    const onEnded = () => {
      setIsPlaying(false);
      const ch = currentChapterRef.current;
      const book = selectedBookRef.current;
      const voice = selectedVoiceRef.current || undefined;
      // Mark chapter as 100% complete
      if (ch !== null && book) {
        saveProgress(ch, audio.duration, audio.duration);
        const nums = book.parts
          .flatMap((p) => p.chapters.map((c) => c.chapter_number))
          .sort((a, b) => a - b);
        const idx = nums.indexOf(ch);
        if (idx >= 0 && idx < nums.length - 1) {
          const nextCh = nums[idx + 1];
          setTimeout(() => {
            const url = getChapterAudioUrl(book.book_id, nextCh, voice);
            setCurrentChapter(nextCh);
            setAudioLoading(true);
            setCurrentTime(0);
            setDuration(0);
            setActiveWordIdx(-1);
            if (audioRef.current) {
              audioRef.current.src = url;
              audioRef.current.load();
              audioRef.current.play().catch(console.error);
            }
            // Load text for next chapter if in read+listen mode
            if (playModeRef.current === 'read+listen') {
              setChapterText('');
              getChapterText(book.book_id, nextCh)
                .then((r) => { setChapterText(r.text); setWordTimings(r.word_timings || []); })
                .catch(console.error);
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

  // ─── Helpers ─────────────────────────────────────────────────────────────────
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

  // ─── Load chapter text ───────────────────────────────────────────────────────
  const loadChapterText = useCallback(async (bookId: string, chNum: number) => {
    setChapterTextLoading(true);
    setChapterText('');
    setWordTimings([]);
    setActiveWordIdx(-1);
    try {
      const r = await getChapterText(bookId, chNum, selectedVoice || undefined);
      setChapterText(r.text);
      setWordTimings(r.word_timings || []);
    } catch (e) {
      console.error(e);
    } finally {
      setChapterTextLoading(false);
    }
  }, [selectedVoice]);

  // ─── Playback ────────────────────────────────────────────────────────────────
  const playChapter = async (chapterNumber: number) => {
    if (!selectedBook) return;

    if (currentChapter === chapterNumber && audioRef.current) {
      if (isPlaying) audioRef.current.pause();
      else audioRef.current.play().catch(console.error);
      return;
    }

    const voice = selectedVoice || undefined;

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

    // Load text if in read+listen mode
    if (playMode === 'read+listen') {
      loadChapterText(selectedBook.book_id, chapterNumber);
    }

    // Get saved progress for this chapter
    const savedProgress = chaptersProgress[chapterNumber] ?? 0;
    // If 100% complete, reset progress (user is replaying from start)
    let restoreTime = 0;
    if (savedProgress > 0 && savedProgress < 100) {
      // Will be restored after audio loads — approximate from percentage
      // We'll seek on the canplay event using a flag
      restoreTime = savedProgress; // stored as percentage, we'll seek after duration is known
    }

    const url = getChapterAudioUrl(selectedBook.book_id, chapterNumber, voice);
    setCurrentChapter(chapterNumber);
    setAudioLoading(true);
    setCurrentTime(0);
    setDuration(0);
    setActiveWordIdx(-1);

    // If chapter was fully played before, reset its progress badge
    if (savedProgress === 100) {
      const resetProgress = { ...chaptersProgressRef.current, [chapterNumber]: 0 };
      setChaptersProgress(resetProgress);
      try {
        localStorage.setItem(`audiobook_progress_${selectedBook.book_id}`, JSON.stringify(resetProgress));
      } catch { /* ignore */ }
    }

    if (audioRef.current) {
      audioRef.current.src = url;
      audioRef.current.load();

      // Restore position once audio is ready (canplay fires with duration known)
      const onCanPlayForRestore = () => {
        const audio = audioRef.current;
        if (audio && restoreTime > 0 && audio.duration) {
          const seekTo = (restoreTime / 100) * audio.duration;
          audio.currentTime = seekTo;
        }
        audio?.removeEventListener('canplay', onCanPlayForRestore);
      };
      if (restoreTime > 0) {
        audioRef.current.addEventListener('canplay', onCanPlayForRestore);
      }

      setTimeout(() => {
        audioRef.current?.play().catch(err => {
          if (err.name === 'NotAllowedError') {
            console.warn('Playback blocked by browser autoplay policy. User interaction required.');
          } else {
            console.error('Audio play error:', err);
          }
        });
      }, 100);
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
    if (currentTime > 3 && audioRef.current) {
      audioRef.current.currentTime = 0;
      return;
    }
    const chs = getAllChapterNumbers();
    const idx = chs.indexOf(currentChapter);
    if (idx > 0) playChapter(chs[idx - 1]);
  };

  const downloadChapter = async (chapterNumber: number, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!selectedBook) return;
    const voice = selectedVoice || undefined;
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

  // ════════════════════════════════════════════════════════════════
  // RENDER: Chat Panel
  // ════════════════════════════════════════════════════════════════
  const renderChatPanel = () => {
    if (!selectedBook || !isChatOpen) return null;

    const handleSendMessage = async (e?: React.FormEvent) => {
      e?.preventDefault();
      const trimmed = chatInput.trim();
      if (!trimmed) return;

      const userMsg: ChatMessage = { role: 'user', content: trimmed };
      const newHistory = [...chatHistory, userMsg];
      setChatHistory(newHistory);
      setChatInput('');
      setIsChatLoading(true);

      // Auto-scroll Down
      setTimeout(() => chatScrollRef.current?.scrollTo({ top: chatScrollRef.current.scrollHeight, behavior: 'smooth' }), 50);

      try {
        const resp = await chatWithBook(
          selectedBook.book_id,
          trimmed,
          chatHistory,
          currentChapter || undefined,
          audioRef.current ? audioRef.current.currentTime : undefined,
          selectedModel,
          selectedModel === 'ollama' ? selectedOllamaModel : undefined
        );
        setChatHistory([...newHistory, { role: 'ai', content: resp.reply }]);
      } catch (err) {
        setChatHistory([...newHistory, { role: 'ai', content: "I'm having trouble reaching the backend. Please check if your API keys are configured." }]);
      } finally {
        setIsChatLoading(false);
        setTimeout(() => chatScrollRef.current?.scrollTo({ top: chatScrollRef.current.scrollHeight, behavior: 'smooth' }), 50);
      }
    };

    return (
      <div className="fixed right-0 top-0 bottom-[112px] w-[24rem] sm:w-[28rem] bg-white shadow-2xl flex flex-col z-50 border-l border-gray-200 transform transition-transform duration-300">
        <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between bg-gradient-to-r from-purple-500 to-indigo-600 text-white">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 font-bold text-lg">
              <Bot className="w-6 h-6" />
              Ask AI
            </div>
            <select
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="ml-2 bg-white/20 hover:bg-white/30 text-white text-xs border border-white/30 rounded-full px-2 py-1 outline-none transition-colors"
            >
              <option value="openai" className="text-gray-900">OpenAI</option>
              <option value="gemini" className="text-gray-900">Gemini</option>
              <option value="claude" className="text-gray-900">Claude</option>
              <option value="ollama" className="text-gray-900">Ollama</option>
            </select>
            {selectedModel === 'ollama' && ollamaModels.length > 0 && (
              <select
                value={selectedOllamaModel}
                onChange={(e) => setSelectedOllamaModel(e.target.value)}
                className="ml-1 bg-white/20 hover:bg-white/30 text-white text-xs border border-white/30 rounded-full px-2 py-1 outline-none transition-colors max-w-[120px] truncate"
              >
                {ollamaModels.map(name => (
                  <option key={name} value={name} className="text-gray-900">{name}</option>
                ))}
              </select>
            )}
          </div>
          <button onClick={() => setIsChatOpen(false)} className="opacity-80 hover:opacity-100 transition-opacity text-white p-1 rounded-full hover:bg-white/20">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div ref={chatScrollRef} className="flex-1 overflow-y-auto p-6 space-y-4 bg-gray-50">
          {chatHistory.length === 0 && (
            <div className="text-center text-gray-500 text-sm mt-10">
              <Bot className="w-12 h-12 mx-auto mb-3 opacity-20 text-indigo-600" />
              <p>Ask anything about <b>{selectedBook.title}</b>.</p>
              <p className="mt-2 text-xs">Ex: "What is this chapter about?", or "Explain from 2:00 to 5:00".</p>
            </div>
          )}
          {chatHistory.map((msg, i) => (
            <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[85%] p-3 rounded-2xl text-sm ${msg.role === 'user' ? 'bg-indigo-600 text-white rounded-br-none' : 'bg-white border border-gray-200 shadow-sm text-gray-800 rounded-bl-none leading-relaxed'}`}>
                {msg.role === 'user' ? (
                  <div className="whitespace-pre-wrap">{msg.content}</div>
                ) : (
                  <ReactMarkdown 
                    remarkPlugins={[remarkGfm]}
                    components={{
                      p: ({node, ...props}) => <p className="mb-2 last:mb-0" {...props} />,
                      h1: ({node, ...props}) => <h1 className="text-xl font-bold mb-2 mt-4 first:mt-0" {...props} />,
                      h2: ({node, ...props}) => <h2 className="text-lg font-bold mb-2 mt-3 first:mt-0" {...props} />,
                      h3: ({node, ...props}) => <h3 className="text-base font-bold mb-2 mt-3 first:mt-0 text-gray-900" {...props} />,
                      ul: ({node, ...props}) => <ul className="list-disc pl-5 mb-2 space-y-1" {...props} />,
                      ol: ({node, ...props}) => <ol className="list-decimal pl-5 mb-2 space-y-1" {...props} />,
                      li: ({node, ...props}) => <li className="" {...props} />,
                      strong: ({node, ...props}) => <strong className="font-semibold text-gray-900" {...props} />,
                      a: ({node, ...props}) => <a className="text-indigo-600 hover:underline" {...props} />,
                      code: ({node, inline, ...props}: any) => 
                        inline 
                          ? <code className="bg-gray-100/80 text-indigo-700 rounded px-1.5 py-0.5 text-xs font-mono" {...props} /> 
                          : <div className="bg-gray-900 rounded-lg p-3 overflow-x-auto mb-2"><code className="text-gray-50 text-xs font-mono" {...props} /></div>
                    }}
                  >
                    {msg.content}
                  </ReactMarkdown>
                )}
              </div>
            </div>
          ))}
          {isChatLoading && (
            <div className="flex justify-start">
              <div className="bg-white border border-gray-200 p-4 rounded-2xl rounded-bl-none shadow-sm flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-indigo-400 animate-bounce"></span>
                <span className="w-2 h-2 rounded-full bg-indigo-400 animate-bounce" style={{ animationDelay: '0.2s' }}></span>
                <span className="w-2 h-2 rounded-full bg-indigo-400 animate-bounce" style={{ animationDelay: '0.4s' }}></span>
              </div>
            </div>
          )}
        </div>

        <div className="p-4 bg-white border-t border-gray-100 shrink-0">
          <form onSubmit={handleSendMessage} className="flex items-center bg-gray-50 border border-gray-200 rounded-full px-4 py-2 focus-within:ring-2 focus-within:ring-indigo-500 transition-all">
            <input 
              type="text"
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              placeholder="Ask a question..."
              className="flex-1 bg-transparent border-none focus:outline-none text-sm py-1 text-gray-900 placeholder-gray-500 font-medium"
            />
            <button 
              type="submit" 
              disabled={isChatLoading || !chatInput.trim()}
              className="p-2 ml-2 rounded-full text-indigo-600 hover:bg-indigo-50 disabled:opacity-50 disabled:bg-transparent transition-colors"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    );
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
    setChapterText('');
    setWordTimings([]);
    setActiveWordIdx(-1);
  };

  const handleVoiceChange = (voiceId: string) => {
    setSelectedVoice(voiceId);
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.src = '';
    }
    setCurrentChapter(null);
    setIsPlaying(false);
    setCurrentTime(0);
    setDuration(0);
    setChapterText('');
    setWordTimings([]);
    setActiveWordIdx(-1);
  };

  const handleTogglePlayMode = () => {
    const newMode: PlayMode = playMode === 'listen' ? 'read+listen' : 'listen';
    setPlayMode(newMode);
    if (newMode === 'read+listen' && currentChapter !== null && selectedBook) {
      loadChapterText(selectedBook.book_id, currentChapter);
    } else {
      setChapterText('');
      setWordTimings([]);
      setActiveWordIdx(-1);
    }
  };

  // ════════════════════════════════════════════════════════════════
  // RENDER: Dashboard (Book List)
  // ════════════════════════════════════════════════════════════════
  const renderBookList = () => {
    const totalBooksCount = books.length;
    let inProgressCount = 0;
    let completedCount = 0;

    books.forEach(b => {
      const pct = allBooksProgress[b.book_id] ?? 0;
      if (pct >= 100) completedCount++;
      else if (pct > 0) inProgressCount++;
    });

    return (
      <div className="flex flex-col h-full bg-gray-50">
        <div className="p-6 border-b border-gray-200 bg-white shadow-sm shrink-0">
          <h2 className="text-2xl font-bold text-gray-800 flex items-center gap-2">
            <Headphones className="w-7 h-7 text-purple-600" />
            Library Dashboard
          </h2>
          <p className="text-gray-600 mt-1">Track your reading progress and manage your audiobooks</p>

          <div className="grid grid-cols-3 gap-4 mt-6">
            <div className="p-4 bg-purple-50 border border-purple-100 rounded-xl">
              <div className="text-purple-600 text-sm font-semibold mb-1">Total Books</div>
              <div className="text-2xl font-bold text-gray-900">{totalBooksCount}</div>
            </div>
            <div className="p-4 bg-blue-50 border border-blue-100 rounded-xl">
              <div className="text-blue-600 text-sm font-semibold mb-1">In Progress</div>
              <div className="text-2xl font-bold text-gray-900">{inProgressCount}</div>
            </div>
            <div className="p-4 bg-green-50 border border-green-100 rounded-xl">
              <div className="text-green-600 text-sm font-semibold mb-1">Completed</div>
              <div className="text-2xl font-bold text-gray-900">{completedCount}</div>
            </div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-6">
          {books.length === 0 ? (
            <div className="text-center py-12 text-gray-500">
              <BookOpen className="w-16 h-16 mx-auto mb-4 opacity-50" />
              <p>No books available</p>
            </div>
          ) : (
            <div className="grid gap-4 lg:grid-cols-2">
              {books.map((book) => {
                const pct = allBooksProgress[book.book_id] ?? 0;
                return (
                  <div
                    key={book.book_id}
                    onClick={() => handleSelectBook(book.book_id)}
                    className="bg-white rounded-xl shadow-sm hover:shadow-md transition-all cursor-pointer p-6 border border-gray-100 hover:border-purple-300 flex flex-col h-full"
                  >
                    <div className="flex items-start gap-4 flex-1">
                      <div className="bg-gradient-to-br from-purple-100 to-indigo-50 p-3 rounded-lg border border-purple-100 shadow-sm shrink-0">
                        <BookMarked className="w-8 h-8 text-purple-600" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <h3 className="text-lg font-bold text-gray-800 truncate">{book.title}</h3>
                        <p className="text-sm text-gray-600 flex items-center gap-1 mt-1 truncate">
                          <User className="w-4 h-4 shrink-0" />
                          {book.author}
                        </p>
                        <p className="text-sm text-gray-500 mt-2 line-clamp-2">{book.description}</p>
                        <div className="flex items-center gap-4 mt-3 text-sm text-gray-500">
                          <span className="flex items-center gap-1 bg-gray-100 px-2 py-1 rounded-md text-gray-600 font-medium">
                            <List className="w-3.5 h-3.5" />
                            {book.total_chapters} Chapters
                          </span>
                        </div>
                      </div>
                    </div>

                    {/* Reading Progress Bar */}
                    <div className="mt-5 border-t border-gray-100 pt-4">
                      <div className="flex items-center justify-between text-xs font-semibold mb-2">
                        <span className={pct === 100 ? 'text-green-600' : pct > 0 ? 'text-purple-600' : 'text-gray-500'}>
                          {pct === 100 ? 'Completed' : pct > 0 ? 'Translating...' : 'Not Started'}
                        </span>
                        <span className="text-gray-900">{pct}%</span>
                      </div>
                      <div className="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
                        <div 
                          className={`h-full transition-all duration-1000 ${pct === 100 ? 'bg-green-500' : 'bg-gradient-to-r from-purple-500 to-indigo-500'}`}
                          style={{ width: `${pct}%` }} 
                        />
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    );
  };

  // ════════════════════════════════════════════════════════════════
  // RENDER: Read+Listen Text Panel
  // ════════════════════════════════════════════════════════════════
  const renderTextPanel = () => {
    if (playMode !== 'read+listen' || currentChapter === null) return null;

    return (
      <div className="flex flex-col flex-1 min-h-0 relative" style={{ background: 'linear-gradient(to bottom, #fefce8 0%, #fffbeb 30%, #fef9c3 100%)' }}>
        {/* Panel Header */}
        <div className="flex items-center justify-between px-6 py-3 border-y border-amber-200 shrink-0" style={{ background: 'linear-gradient(135deg, #fbbf24 0%, #f59e0b 100%)' }}>
          <div className="flex items-center gap-2.5 text-sm font-bold text-amber-900 min-w-0">
            <BookText className="w-5 h-5 shrink-0" />
            <span className="truncate">Chapter {currentChapter}: {getChapterTitle(currentChapter)}</span>
          </div>
          <div className="flex items-center gap-2 shrink-0 ml-2">
            {chapterTextLoading && (
              <div className="flex items-center gap-1.5 text-xs text-amber-800 bg-amber-100 px-2 py-1 rounded-full">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Loading…
              </div>
            )}
            {!chapterTextLoading && wordTimings.length > 0 && (
              <div className="text-xs text-amber-800 bg-amber-100 px-2 py-1 rounded-full font-medium">
                📖 {wordTimings.length} words
              </div>
            )}
          </div>
        </div>

        {/* Scrollable text — fills all remaining height */}
        <div
          ref={textPanelRef}
          className="flex-1 overflow-y-auto px-8 py-6 pb-28 min-h-0"
          style={{ scrollBehavior: 'smooth', lineHeight: '2.2' }}
        >
          {chapterTextLoading ? (
            <div className="flex items-center justify-center h-full text-amber-600 gap-3">
              <Loader2 className="w-6 h-6 animate-spin" />
              <span className="text-lg font-medium">Loading chapter text…</span>
            </div>
          ) : !chapterText ? (
            <p className="text-center text-amber-400 mt-8 text-lg">No text available.</p>
          ) : wordTimings.length > 0 ? (
            // Karaoke mode — word-by-word spans
            <p className="text-lg font-serif max-w-3xl mx-auto">
              {wordTimings.map((tw, i) => {
                const isActive = i === activeWordIdx;
                const isPast = i < activeWordIdx;
                return (
                  <span
                    key={i}
                    ref={isActive ? activeWordRef : null}
                    className={`inline-block transition-all duration-150 rounded-md px-1 py-0.5 mx-[1px] ${
                      isActive
                        ? 'bg-amber-400 text-amber-950 font-bold shadow-lg scale-110'
                        : isPast
                        ? 'text-amber-700/50'
                        : 'text-amber-950'
                    }`}
                    style={isActive ? { boxShadow: '0 0 12px rgba(245, 158, 11, 0.5)' } : undefined}
                  >
                    {tw.word}
                  </span>
                );
              })}
            </p>
          ) : (
            // Audio not yet started — show plain text
            <p className="whitespace-pre-line text-lg font-serif text-amber-950 max-w-2xl mx-auto">{chapterText}</p>
          )}
        </div>

        {/* Bottom fade overlay */}
        <div className="absolute bottom-0 left-0 right-0 h-8 pointer-events-none" style={{ background: 'linear-gradient(to top, #fef9c3, transparent)' }} />
      </div>
    );
  };

  // ════════════════════════════════════════════════════════════════
  // RENDER: Audiobook View
  // ════════════════════════════════════════════════════════════════
  const renderAudiobook = () => {
    if (!selectedBook) return null;
    const parts = selectedBook.parts || [];
    const playerBarHeight = currentChapter !== null ? 'pb-28' : '';

    return (
      <div className="flex flex-col h-full">
        {/* Book Header */}
        <div className="p-6 border-b border-gray-200 bg-gradient-to-r from-purple-50 to-indigo-50 shrink-0">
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

        {/* Chapter list + Text panel */}
        <div className={`flex flex-col flex-1 overflow-hidden ${playMode === 'read+listen' ? 'lg:flex-row' : ''}`}>
          {/* Chapter list — shrinks when Read+Listen panel is shown */}
          <div className={`overflow-y-auto p-6 ${currentChapter !== null ? 'pb-28' : ''} ${playMode === 'read+listen' ? 'lg:flex-[0_0_50%]' : 'flex-1'}`}>
            {parts.map((part) => (
              <div key={part.part_number} className="mb-4">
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

                {expandedPart === part.part_number && (
                  <div className="mt-2 ml-4 space-y-1">
                    {part.chapters.map((chapter) => {
                      const status = audioStatus?.chapters[String(chapter.chapter_number)];
                      const isCurrentlyPlaying = currentChapter === chapter.chapter_number && isPlaying;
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

                          <div className="flex items-center gap-2 shrink-0">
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
                              {/* Progress ring badge */}
                              {(() => {
                                const pct = chaptersProgress[chapter.chapter_number] ?? 0;
                                const r = 8, circ = 2 * Math.PI * r;
                                return (
                                  <div className="relative w-5 h-5 flex items-center justify-center shrink-0" title={pct > 0 ? `${pct}% played` : undefined}>
                                    {status === 'generating' ? (
                                      <Loader2 className="w-4 h-4 text-purple-500 animate-spin" />
                                    ) : (
                                      <svg width="20" height="20" viewBox="0 0 20 20">
                                        {/* Track */}
                                        <circle cx="10" cy="10" r={r} fill="none" stroke={pct > 0 ? '#e5e7eb' : '#d1d5db'} strokeWidth="2.5" />
                                        {/* Fill */}
                                        {pct > 0 && (
                                          <circle
                                            cx="10" cy="10" r={r} fill="none"
                                            stroke={pct >= 100 ? '#22c55e' : '#a855f7'}
                                            strokeWidth="2.5"
                                            strokeDasharray={circ}
                                            strokeDashoffset={circ - (pct / 100) * circ}
                                            strokeLinecap="round"
                                            transform="rotate(-90 10 10)"
                                          />
                                        )}
                                        {pct === 0 && status !== 'ready' && (
                                          <circle cx="10" cy="10" r="3" fill="#d1d5db" />
                                        )}
                                        {pct === 0 && status === 'ready' && (
                                          <circle cx="10" cy="10" r="3" fill="#a855f7" opacity="0.4" />
                                        )}
                                        {pct >= 100 && (
                                          <path d="M7 10l2 2 4-4" stroke="#22c55e" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" fill="none" />
                                        )}
                                      </svg>
                                    )}
                                    {pct > 0 && pct < 100 && (
                                      <span className="absolute -top-3 left-1/2 -translate-x-1/2 text-[9px] font-bold text-purple-700 whitespace-nowrap">{pct}%</span>
                                    )}
                                  </div>
                                );
                              })()}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Text panel (Read+Listen) */}
          {renderTextPanel()}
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
    const progressPct = duration ? (currentTime / duration) * 100 : 0;
    const voiceName = voices.find((v) => v.id === selectedVoice)?.name ?? '';

    return (
      <div
        className="fixed bottom-0 left-0 right-0 z-50 text-white"
        style={{
          background: 'linear-gradient(135deg, #0f0c29 0%, #302b63 50%, #24243e 100%)',
          boxShadow: '0 -4px 30px rgba(139, 92, 246, 0.3)',
        }}
      >
        {/* Progress Bar */}
        <div
          ref={progressRef}
          onClick={handleProgressClick}
          className="w-full h-1 cursor-pointer group relative"
          style={{ background: 'rgba(255,255,255,0.1)' }}
        >
          <div
            className="h-full transition-all duration-150 relative"
            style={{
              width: `${progressPct}%`,
              background: 'linear-gradient(90deg, #a855f7, #818cf8)',
            }}
          >
            <div className="absolute right-0 top-1/2 -translate-y-1/2 w-3 h-3 bg-white rounded-full opacity-0 group-hover:opacity-100 transition-opacity shadow-[0_0_8px_rgba(168,85,247,0.8)]" />
          </div>
        </div>

        <div className="flex items-center gap-3 px-4 py-3 max-w-5xl mx-auto">
          {/* Chapter Info */}
          <div className="flex items-center gap-3 min-w-0 flex-1">
            {/* Animated icon */}
            <div
              className="relative shrink-0 w-10 h-10 rounded-xl flex items-center justify-center"
              style={{ background: 'linear-gradient(135deg, #a855f7, #6366f1)' }}
            >
              <Headphones className="w-5 h-5 text-white" />
              {isPlaying && (
                <span className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 bg-green-400 rounded-full border-2 border-[#0f0c29] animate-pulse" />
              )}
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold truncate text-white/95">
                Chapter {currentChapter}: {getChapterTitle(currentChapter)}
              </p>
              <div className="flex items-center gap-2">
                <p className="text-xs text-purple-300 truncate">{getPartForChapter(currentChapter)}</p>
                {voiceName && (
                  <span className="hidden sm:flex items-center gap-1 text-[10px] text-white/40 bg-white/10 px-1.5 py-0.5 rounded-full shrink-0">
                    <Mic className="w-2.5 h-2.5" />
                    {voiceName}
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Controls */}
          <div className="flex items-center gap-1 shrink-0">
            <button
              onClick={playPrev}
              disabled={!hasPrev}
              className="p-2 rounded-full disabled:opacity-30 transition-all hover:bg-white/10 active:scale-95"
            >
              <SkipBack className="w-5 h-5" />
            </button>
            <button
              onClick={togglePlayPause}
              className="w-12 h-12 rounded-full flex items-center justify-center transition-all active:scale-95 shrink-0"
              style={{
                background: 'linear-gradient(135deg, #a855f7, #6366f1)',
                boxShadow: isPlaying ? '0 0 20px rgba(168,85,247,0.6)' : '0 0 10px rgba(168,85,247,0.3)',
              }}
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
              className="p-2 rounded-full disabled:opacity-30 transition-all hover:bg-white/10 active:scale-95"
            >
              <SkipForward className="w-5 h-5" />
            </button>
          </div>

          {/* Right: time + mode toggle + download */}
          <div className="flex items-center gap-2 shrink-0">
            <div className="text-xs text-white/50 min-w-[90px] text-right tabular-nums">
              {formatTime(currentTime)} <span className="text-white/30">/</span> {formatTime(duration)}
            </div>

            {/* Read+Listen Toggle */}
            <button
              onClick={handleTogglePlayMode}
              title={playMode === 'listen' ? 'Switch to Read + Listen' : 'Switch to Listen only'}
              className={`flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full border transition-all font-semibold active:scale-95 ${
                playMode === 'read+listen'
                  ? 'bg-amber-400 text-gray-900 border-amber-400 shadow-[0_0_12px_rgba(251,191,36,0.4)]'
                  : 'bg-white/10 text-white/70 border-white/20 hover:bg-white/20 hover:text-white'
              }`}
            >
              <BookText className="w-4 h-4" />
              <span className="hidden sm:inline">
                {playMode === 'read+listen' ? 'Read + Listen' : 'Read'}
              </span>
            </button>

            <button
              onClick={(e) => downloadChapter(currentChapter!, e)}
              className="p-2 rounded-full transition-all hover:bg-white/10 active:scale-95 text-white/50 hover:text-white"
              title="Download this chapter"
            >
              <Download className="w-4 h-4" />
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
                      <optgroup key={accent} label={`${accent === 'American' ? '🇺🇸' : accent === 'British' ? '🇬🇧' : '🇦🇺'} ${accent}`}>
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
      <div className="flex-1 overflow-hidden max-w-5xl mx-auto w-full relative">
        {view === 'bookList' && renderBookList()}
        {view === 'audiobook' && renderAudiobook()}
        {renderChatPanel()}
      </div>

      {/* Floating Chat Toggle Button (Visible when reading a book) */}
      {selectedBook && !isChatOpen && (
        <button
          onClick={() => setIsChatOpen(true)}
          className="fixed bottom-32 right-8 bg-gradient-to-r from-purple-600 to-indigo-600 text-white p-4 rounded-full shadow-lg hover:shadow-xl hover:scale-105 transform transition-all z-50"
        >
          <MessageSquare className="w-6 h-6" />
        </button>
      )}

      {/* Audio Player Bar */}
      {renderPlayerBar()}
    </div>
  );
}
