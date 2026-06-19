import os
import dotenv

def load_env() -> None:
    dotenv.load_dotenv()

dotenv.load_dotenv()

def get_required(key: str) -> str:
    val = os.environ.get(key)
    if not val:
        raise EnvironmentError(f"Missing required environment variable: {key}")
    return val

def get_optional(key: str, default: str) -> str:
    val = os.environ.get(key)
    if not val:
        return default
    return val

GROQ_API_KEY = get_required("GROQ_API_KEY")
TAVILY_API_KEY = get_required("TAVILY_API_KEY")
APIFY_API_TOKEN = get_required("APIFY_API_TOKEN")


GROQ_RPM_LIMIT = int(get_optional("GROQ_RPM_LIMIT", "30"))
GROQ_TPM_LIMIT_8B = int(get_optional("GROQ_TPM_LIMIT_8B", "6000"))
TAVILY_MONTHLY_CREDIT_LIMIT = int(get_optional("TAVILY_MONTHLY_CREDIT_LIMIT", "1000"))
TAVILY_CREDIT_SAFETY_MARGIN = 100
APIFY_MONTHLY_BUDGET_USD = float(get_optional("APIFY_MONTHLY_BUDGET_USD", "5.0"))
APIFY_BUDGET_SAFETY_MARGIN = 0.50
MAX_CONCURRENCY = int(get_optional("MAX_CONCURRENCY", "4"))

SNIPPET_MAX_CHARS = 500
CITED_SNIPPET_MAX_CHARS = 200
MAX_SNIPPETS_TO_EVALUATOR = 8
QUALITY_PASS_THRESHOLD = 3.0
QUALITY_FAIL_FLOOR = 2

GROQ_MODEL_GENERATION = "meta-llama/llama-4-scout-17b-16e-instruct"
GROQ_MODEL_EVALUATION = "llama-3.3-70b-versatile"

LINKEDIN_ACTOR_ID = "2SyF0bVxmgGr8IVCZ"
