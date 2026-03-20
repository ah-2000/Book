# Books Assistant

A standalone RAG-powered book reading companion. Ask questions, explore chapters, and chat with your books using AI.

## Architecture

- **Backend**: FastAPI + LangChain + Ollama (llama3.1) + FAISS + HuggingFace Embeddings
- **Frontend**: Next.js 15 + React 19 + TypeScript + Tailwind CSS v4

## Quick Start

### Prerequisites

- Python 3.10+
- Node.js 18+
- Ollama running with `llama3.1:latest` model

### Backend

```bash
cd backend
pip install -r requirements.txt

# Set environment variables (or create .env file)
# OLLAMA_HOST=http://localhost:11434
# OLLAMA_MODEL=llama3.1:latest

# Run the server (port 8001)
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### Frontend

```bash
cd frontend
npm install

# Create .env.local with:
# NEXT_PUBLIC_API_URL=http://localhost:8001

npm run dev
```

## Data Setup

The backend expects data in these directories (relative to `backend/`):

```
data/
  raw/Books/          # Original PDF files
  structured/books/   # Preprocessed JSON files
  indices/books/      # FAISS vector indices
```

### Processing Pipeline

1. **Preprocess** PDFs to structured JSON:
   ```bash
   cd backend
   python -m scripts.preprocessing.preprocess_books
   # or for v2 (smart page detection):
   python -m scripts.preprocessing.preprocess_books_v2
   ```

2. **Build** FAISS index:
   ```bash
   python -m scripts.indexing.build_index_books
   ```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check |
| GET | `/api/books` | List all books |
| GET | `/api/books/{id}` | Book details with chapters |
| GET | `/api/books/{id}/chapters/{num}` | Chapter content |
| POST | `/api/books/chat` | Chat with a book |
| GET | `/api/sessions` | List chat sessions |
| GET | `/api/sessions/{id}/history` | Session history |
| DELETE | `/api/sessions/{id}` | Delete session |

## Environment Variables

### Backend (.env)
| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3.1:latest` | LLM model name |

### Frontend (.env.local)
| Variable | Default | Description |
|----------|---------|-------------|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8001` | Backend API URL |
