from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from faster_whisper import WhisperModel
from sentence_transformers import SentenceTransformer
from pypdf import PdfReader
from sklearn.metrics.pairwise import cosine_similarity
from langchain_groq import ChatGroq
import tempfile
import os
import traceback

load_dotenv()

app = Flask(__name__)
CORS(app)

# ---------------------------------------------------
# CONFIG
# ---------------------------------------------------
PDF_PATH = r"C:\Users\ashis\Downloads\College-Enquiry-main\mohit_project\RIMT_Bareilly_Information_For_RAG.pdf"
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# ---------------------------------------------------
# VALIDATION
# ---------------------------------------------------
if not os.path.exists(PDF_PATH):
    raise FileNotFoundError(f"PDF file not found: {PDF_PATH}")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY not found in .env file")

# ---------------------------------------------------
# HELPERS
# ---------------------------------------------------
def split_text(text, chunk_size=800, overlap=150):
    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - overlap

    return chunks


def load_pdf_chunks(pdf_path):
    reader = PdfReader(pdf_path)
    full_text = ""

    for page in reader.pages:
        page_text = page.extract_text()
        if page_text and page_text.strip():
            full_text += page_text + "\n"

    if not full_text.strip():
        raise ValueError("No readable text found in the PDF.")

    return split_text(full_text)


def retrieve_context(query, top_k=2):
    query_embedding = embedding_model.encode([query])
    scores = cosine_similarity(query_embedding, doc_embeddings)[0]

    ranked = sorted(
        enumerate(scores),
        key=lambda x: x[1],
        reverse=True
    )[:top_k]

    contexts = [documents[i] for i, _ in ranked]
    best_score = float(ranked[0][1]) if ranked else 0.0

    return "\n\n".join(contexts), best_score


# ---------------------------------------------------
# LOAD MODELS ONCE
# ---------------------------------------------------
print("Loading PDF...")
documents = load_pdf_chunks(PDF_PATH)
print(f"Loaded {len(documents)} chunks from PDF.")

print("Loading embedding model...")
embedding_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
doc_embeddings = embedding_model.encode(documents)
print("Embedding model loaded.")

print("Loading Whisper model...")
whisper_model = WhisperModel(
    "base",
    device="cpu",
    compute_type="int8"
)
print("Whisper model loaded.")

print("Loading Groq model...")
llm = ChatGroq(
    model="llama-3.1-8b-instant",
    api_key=GROQ_API_KEY
)
print("Groq model loaded.")

# ---------------------------------------------------
# ROUTES
# ---------------------------------------------------
@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "status": "ok",
        "message": "RIMT chatbot backend is running successfully."
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "healthy",
        "pdf_chunks": len(documents)
    })


@app.route("/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json(silent=True)

        if not data:
            return jsonify({"reply": "Invalid request. JSON body is required."}), 400

        query = data.get("message", "").strip()

        if not query:
            return jsonify({"reply": "Please enter a valid question."}), 400

        context, score = retrieve_context(query, top_k=2)

        prompt = f"""
You are a helpful AI assistant for Rajshree Institute of Management and Technology (RIMT), Bareilly.

Answer ONLY from the context below.
If the answer is not clearly available in the context, say exactly:
"Answer is not available in the provided document."

Context:
{context}

Question:
{query}

Instructions:
- Give a short, clear, accurate answer.
- Do not make up information.
- Keep the language simple.
"""

        response = llm.invoke(prompt)

        return jsonify({
            "reply": response.content.strip(),
            "similarity_score": round(score, 4)
        })

    except Exception as e:
        print("CHAT ERROR:")
        traceback.print_exc()
        return jsonify({
            "reply": f"Server error: {str(e)}"
        }), 500


@app.route("/listen", methods=["POST"])
def listen():
    try:
        if "audio" not in request.files:
            return jsonify({"recognized_text": "No audio file received."}), 400

        audio_file = request.files["audio"]

        if not audio_file.filename:
            return jsonify({"recognized_text": "Empty audio file."}), 400

        with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tmp:
            temp_path = tmp.name
            audio_file.save(temp_path)

        try:
            segments, info = whisper_model.transcribe(
                temp_path,
                vad_filter=True
            )

            transcript_parts = []
            for segment in segments:
                text = segment.text.strip()
                if text:
                    transcript_parts.append(text)

            recognized_text = " ".join(transcript_parts).strip()

            if not recognized_text:
                recognized_text = "No speech detected."

            return jsonify({
                "recognized_text": recognized_text,
                "language": getattr(info, "language", "unknown")
            })

        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    except Exception as e:
        print("VOICE ERROR:")
        traceback.print_exc()
        return jsonify({
            "recognized_text": f"Voice transcription error: {str(e)}"
        }), 500


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)