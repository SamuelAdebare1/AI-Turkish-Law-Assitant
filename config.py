# Path to parsed legal documents folder
PARSED_DIR = "./parsed"

# ChromaDB
CHROMA_DB_PATH = "./constitution_db"
COLLECTION_NAME = "turkish_constitution"

# Embedding model — multilingual, handles Turkish and English
EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"

# GPT4All model
GPT4ALL_MODEL = "Meta-Llama-3.1-8B-Instruct-128k-Q4_0.gguf"

# RAG settings
TOP_K_RESULTS = 3
MAX_TOKENS = 512
TEMPERATURE = 0.1
# Context window for GPT4All (tokens). 4096 is safe on most machines.
N_CTX = 4096
# Max characters per article in the prompt (~750 tokens each for top_k=3 leaves room for answer)
CONTEXT_CHARS_PER_ARTICLE = 800

# Legal assistant system prompt
SYSTEM_PROMPT = """You are a Turkish legal expert specializing in Turkish law.
The context you receive is in Turkish. Answer questions based ONLY on the
provided legal articles. Always cite the specific article number(s) and
the law/document name you are drawing from. If the answer cannot be found
in the provided context, state this clearly and do not speculate.
Respond in the same language as the user's question (Turkish or English).
If the user asks in English, translate the relevant parts of the Turkish
articles as needed to form your answer."""
