"""
=================================================================================
PROJECT:     Secure AI System
MODULE:      Agent Architecture Discovery Engine
FILE:        xenon_code_analyzer.py
DESIGN PATTERN: Interpreter / Visitor — fetches source code from cloud services,
             parses import statements, and classifies every discovered dependency
             into: AI frameworks, LLM clients, vector stores, object storage,
             relational/NoSQL databases, message queues, and external HTTP APIs.
             Results are injected into the GraphBuilder as code-level connection nodes.
             Group 54 (Xenon) — inert, observational layer.
=================================================================================
"""

from __future__ import annotations

import io
import logging
import os
import re
import time
import zipfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)

# ── Import Pattern Signatures ──────────────────────────────────────────────────
# Each entry: package regex → (category, friendly_name, connection_type)
# connection_type: "internal_cloud" | "external" | "ai_framework" | "llm" | "vector_db" | "storage" | "database" | "cache" | "queue"

IMPORT_SIGNATURES: List[Dict[str, Any]] = [
    # ── AI Frameworks ──────────────────────────────────────────────────────
    {"pkg": r"\blangchain\b",          "name": "LangChain",           "category": "ai_framework", "location": "external"},
    {"pkg": r"\bcrewai\b",             "name": "CrewAI",              "category": "ai_framework", "location": "external"},
    {"pkg": r"\bautogen\b",            "name": "AutoGen",             "category": "ai_framework", "location": "external"},
    {"pkg": r"\bllama_index\b|llamaindex", "name": "LlamaIndex",      "category": "ai_framework", "location": "external"},
    {"pkg": r"\bsemantic_kernel\b",    "name": "Semantic Kernel",     "category": "ai_framework", "location": "external"},
    {"pkg": r"\bhaystack\b",           "name": "Haystack",            "category": "ai_framework", "location": "external"},
    {"pkg": r"\bdspy\b",               "name": "DSPy",                "category": "ai_framework", "location": "external"},
    {"pkg": r"\bautogpt\b",            "name": "AutoGPT",             "category": "ai_framework", "location": "external"},
    # ── LLM Providers ─────────────────────────────────────────────────────
    {"pkg": r"\bopenai\b",             "name": "OpenAI SDK",          "category": "llm",          "location": "external"},
    {"pkg": r"\banthropics?\b",        "name": "Anthropic Claude",    "category": "llm",          "location": "external"},
    {"pkg": r"\bcohere\b",             "name": "Cohere API",          "category": "llm",          "location": "external"},
    {"pkg": r"\bgroq\b",               "name": "Groq API",            "category": "llm",          "location": "external"},
    {"pkg": r"\bmistralai\b",          "name": "MistralAI",           "category": "llm",          "location": "external"},
    {"pkg": r"\btransformers\b",       "name": "HuggingFace Transformers", "category": "llm",     "location": "external"},
    {"pkg": r"\bgoogle\.generativeai\b|genai", "name": "Google Gemini", "category": "llm",        "location": "external"},
    {"pkg": r"\btogethers?\b",         "name": "Together AI",         "category": "llm",          "location": "external"},
    # ── Vector Databases ───────────────────────────────────────────────────
    {"pkg": r"\bpinecone\b",           "name": "Pinecone",            "category": "vector_db",    "location": "external"},
    {"pkg": r"\bweaviate\b",           "name": "Weaviate",            "category": "vector_db",    "location": "internal_cloud"},
    {"pkg": r"\bqdrant\b",             "name": "Qdrant",              "category": "vector_db",    "location": "internal_cloud"},
    {"pkg": r"\bchromadb\b",           "name": "ChromaDB",            "category": "vector_db",    "location": "internal_cloud"},
    {"pkg": r"\bmilvus\b",             "name": "Milvus",              "category": "vector_db",    "location": "internal_cloud"},
    {"pkg": r"\bpgvector\b",           "name": "pgvector (Postgres)", "category": "vector_db",    "location": "internal_cloud"},
    # ── Object Storage ─────────────────────────────────────────────────────
    {"pkg": r"\bboto3\b",              "name": "AWS SDK (boto3)",     "category": "storage",      "location": "internal_cloud"},
    {"pkg": r"\bs3fs\b",               "name": "S3 Filesystem",       "category": "storage",      "location": "internal_cloud"},
    {"pkg": r"\bjboto\b",              "name": "S3 (jboto)",          "category": "storage",      "location": "internal_cloud"},
    {"pkg": r"\bgoogle\.cloud\.storage\b", "name": "GCS",             "category": "storage",      "location": "internal_cloud"},
    {"pkg": r"\bazure\.storage\b",     "name": "Azure Blob Storage",  "category": "storage",      "location": "internal_cloud"},
    # ── Relational Databases ───────────────────────────────────────────────
    {"pkg": r"\bpsycopg2\b|psycopg\b", "name": "PostgreSQL (psycopg2)", "category": "database",  "location": "internal_cloud"},
    {"pkg": r"\bsqlalchemy\b",         "name": "SQLAlchemy",          "category": "database",     "location": "internal_cloud"},
    {"pkg": r"\bpymysql\b|mysql\.connector", "name": "MySQL",         "category": "database",     "location": "internal_cloud"},
    {"pkg": r"\bsqlite3\b",            "name": "SQLite",              "category": "database",     "location": "internal_cloud"},
    {"pkg": r"\bbigquery\b",           "name": "BigQuery",            "category": "database",     "location": "internal_cloud"},
    {"pkg": r"\bamazon_rds\b|rds_data", "name": "Amazon RDS",         "category": "database",     "location": "internal_cloud"},
    # ── NoSQL Databases ────────────────────────────────────────────────────
    {"pkg": r"\bpymongo\b|motor\b",    "name": "MongoDB",             "category": "database",     "location": "internal_cloud"},
    {"pkg": r"\bdynamodb\b",           "name": "DynamoDB",            "category": "database",     "location": "internal_cloud"},
    {"pkg": r"\bfirestore\b",          "name": "Firestore",           "category": "database",     "location": "internal_cloud"},
    {"pkg": r"\bcassandra\b",          "name": "Cassandra",           "category": "database",     "location": "internal_cloud"},
    # ── Cache ──────────────────────────────────────────────────────────────
    {"pkg": r"\bredis\b",              "name": "Redis",               "category": "cache",        "location": "internal_cloud"},
    {"pkg": r"\bmemcache\b|pylibmc\b", "name": "Memcached",           "category": "cache",        "location": "internal_cloud"},
    # ── Message Queues ─────────────────────────────────────────────────────
    {"pkg": r"\baiobotocore\b|sqs\b",  "name": "AWS SQS",             "category": "queue",        "location": "internal_cloud"},
    {"pkg": r"\bkafka\b|confluent_kafka", "name": "Kafka",            "category": "queue",        "location": "internal_cloud"},
    {"pkg": r"\bpika\b|aio_pika\b",    "name": "RabbitMQ",            "category": "queue",        "location": "internal_cloud"},
    {"pkg": r"\bgoogle\.pubsub\b",     "name": "GCP Pub/Sub",         "category": "queue",        "location": "internal_cloud"},
    # ── External HTTP / Search ─────────────────────────────────────────────
    {"pkg": r"\btavily\b",             "name": "Tavily Search",       "category": "external_api", "location": "external"},
    {"pkg": r"\bserpapi\b",            "name": "SerpAPI",             "category": "external_api", "location": "external"},
    {"pkg": r"\bnewsapi\b",            "name": "NewsAPI",             "category": "external_api", "location": "external"},
    {"pkg": r"\bslack_sdk\b|slack_bolt", "name": "Slack SDK",         "category": "external_api", "location": "external"},
    {"pkg": r"\btwilio\b",             "name": "Twilio",              "category": "external_api", "location": "external"},
    {"pkg": r"\brequests\b|httpx\b|aiohttp\b", "name": "HTTP Client", "category": "external_api", "location": "external"},
    # ── Observability / Tracing ────────────────────────────────────────────
    {"pkg": r"\blangfuse\b",           "name": "Langfuse (Tracing)",  "category": "observability","location": "external"},
    {"pkg": r"\bwandb\b",              "name": "W&B (Weights & Biases)", "category": "observability", "location": "external"},
    {"pkg": r"\bmlflow\b",             "name": "MLflow",              "category": "observability","location": "internal_cloud"},
]

# Patterns to scan in source code for S3 bucket names, DB connection strings, etc.
RESOURCE_EXTRACTION_PATTERNS = [
    # S3 bucket names
    (r"s3://([a-zA-Z0-9\-_\.]+)",         "s3_bucket"),
    (r"Bucket\s*=\s*['\"]([^'\"]+)['\"]", "s3_bucket"),
    # DB connection strings
    (r"postgresql[+\w]*://[^@]+@([^/:\s]+)", "db_host"),
    (r"mysql[+\w]*://[^@]+@([^/:\s]+)",      "db_host"),
    (r"mongodb(\+srv)?://[^@]+@([^/:\s]+)",  "db_host"),
    (r"redis://([^/:\s]+)",                   "redis_host"),
    # HTTP API base URLs
    (r"https?://([a-zA-Z0-9\-\.]+\.[a-z]{2,})/", "api_host"),
    # GCS buckets
    (r"gs://([a-zA-Z0-9\-_\.]+)",            "gcs_bucket"),
    # DynamoDB table names
    (r"TableName\s*=\s*['\"]([^'\"]+)['\"]", "dynamodb_table"),
]


# ── Data Models ───────────────────────────────────────────────────────────────

@dataclass
class ImportFinding:
    """A single import/dependency found in the source code."""
    package:       str           # raw import string (e.g. "from langchain import ...")
    library_name:  str           # resolved name (e.g. "LangChain")
    category:      str           # ai_framework | llm | vector_db | storage | database | etc.
    location:      str           # "internal_cloud" | "external"
    source_file:   str = ""      # which file this was found in
    confidence:    float = 1.0


@dataclass
class ResourceReference:
    """A concrete cloud resource reference found in code (bucket name, DB host, etc.)"""
    resource_type: str    # s3_bucket | db_host | redis_host | api_host | etc.
    value:         str    # the extracted value
    source_file:   str = ""


@dataclass
class CodeAnalysisResult:
    """Full analysis result for one cloud workload."""
    workload_name:    str
    files_analysed:   int = 0
    import_findings:  List[ImportFinding]   = field(default_factory=list)
    resource_refs:    List[ResourceReference] = field(default_factory=list)
    raw_imports:      Set[str]              = field(default_factory=set)
    fetch_error:      Optional[str]         = None
    source:           str                   = "live"  # live | demo | unavailable


# ── Code Fetcher ──────────────────────────────────────────────────────────────

class CodeFetcher:
    """
    Fetches source code from cloud workloads.
    Supports: AWS Lambda (downloads zip), AWS ECS (inspects task definition),
    GCP Cloud Run (inspects service YAML), Demo (returns simulated code).
    """

    def __init__(self, connector_type: str, aws_client_factory=None, gcp_project: str = ""):
        self._type = connector_type          # "AWS" | "GCP" | "DEMO"
        self._aws  = aws_client_factory      # callable(service) → boto3 client
        self._gcp_project = gcp_project

    def fetch(self, workload_name: str, runtime_type: str) -> Dict[str, str]:
        """
        Returns {filename: source_code_str} dict.
        Empty dict means code could not be retrieved.
        """
        try:
            if self._type == "AWS":
                return self._fetch_aws(workload_name, runtime_type)
            if self._type == "GCP":
                return self._fetch_gcp(workload_name)
            return self._demo_code(workload_name)
        except Exception as exc:
            logger.warning("CodeFetcher.fetch(%s) failed: %s", workload_name, exc)
            return {}

    # ── AWS Code Fetching ──────────────────────────────────────────────────

    def _fetch_aws(self, name: str, runtime_type: str) -> Dict[str, str]:
        if runtime_type in ("Lambda",):
            return self._fetch_lambda(name)
        if runtime_type in ("ECS", "Fargate"):
            return self._fetch_ecs_task_def(name)
        # EC2, EKS, SageMaker — return env/config info
        return self._fetch_env_description(name)

    def _fetch_lambda(self, function_name: str) -> Dict[str, str]:
        """Download Lambda function zip and extract Python/JS/TS source files."""
        import urllib.request
        try:
            lmb = self._aws("lambda")
            resp = lmb.get_function(FunctionName=function_name)
            code_url = resp.get("Code", {}).get("Location")
            if not code_url:
                return {}

            # Download zip (presigned URL, read-only)
            with urllib.request.urlopen(code_url, timeout=15) as r:
                zip_bytes = r.read()

            files: Dict[str, str] = {}
            with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
                for name in zf.namelist():
                    if name.endswith((".py", ".js", ".ts", ".mjs")) and not name.startswith("__"):
                        try:
                            content = zf.read(name).decode("utf-8", errors="ignore")
                            if len(content) < 500_000:  # skip huge generated files
                                files[name] = content
                        except Exception:
                            pass
            logger.info("Lambda %s: extracted %d source files", function_name, len(files))
            return files
        except Exception as exc:
            logger.debug("Lambda code fetch failed for %s: %s", function_name, exc)
            return {}

    def _fetch_ecs_task_def(self, service_name: str) -> Dict[str, str]:
        """Return ECS task definition JSON as pseudo-source for import scanning."""
        try:
            ecs = self._aws("ecs")
            # Find the task definition for this service
            services = ecs.describe_services(
                cluster="default",
                services=[service_name]
            ).get("services", [])
            if not services:
                return {}
            task_def_arn = services[0].get("taskDefinition", "")
            td = ecs.describe_task_definition(taskDefinition=task_def_arn)
            import json
            return {"task_definition.json": json.dumps(td, default=str, indent=2)}
        except Exception as exc:
            logger.debug("ECS task def fetch failed for %s: %s", service_name, exc)
            return {}

    def _fetch_env_description(self, name: str) -> Dict[str, str]:
        """Return a pseudo-file containing env var keys for import inference."""
        return {"env_description.txt": f"# Workload: {name}\n# Env vars analysed for import signals\n"}

    # ── GCP Code Fetching ──────────────────────────────────────────────────

    def _fetch_gcp(self, service_name: str) -> Dict[str, str]:
        """
        For Cloud Run services, fetch the service YAML spec.
        Actual source code retrieval would require source repo access.
        """
        try:
            from google.cloud import run_v2
            client = run_v2.ServicesClient()
            svc = client.get_service(name=f"projects/{self._gcp_project}/locations/-/services/{service_name}")
            env_text = "\n".join(
                f"{e.name}={e.value}" for c in svc.template.containers for e in c.env
            )
            return {"cloud_run_env.txt": env_text}
        except Exception as exc:
            logger.debug("GCP code fetch failed for %s: %s", service_name, exc)
            return {}

    # ── Demo Simulated Code ────────────────────────────────────────────────

    def _demo_code(self, workload_name: str) -> Dict[str, str]:
        """Return realistic simulated source code for each known demo workload."""
        DEMO_CODE: Dict[str, Dict[str, str]] = {
            "customer-support-agent": {
                "agent.py": """\
from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_openai import ChatOpenAI
from langchain_pinecone import PineconeVectorStore
from langchain.tools.retriever import create_retriever_tool
import openai
import psycopg2
import boto3
import redis

# S3 for document retrieval
s3 = boto3.client('s3')
s3.get_object(Bucket='sensitive-docs-prod', Key='customer_pii.csv')

# PostgreSQL connection
conn = psycopg2.connect("postgresql://admin@prod-db.internal:5432/customers")

# Redis cache
cache = redis.Redis(host='cache.internal', port=6379)

# Pinecone vector store
vectorstore = PineconeVectorStore(index_name="customer-embeddings", namespace="cx")

# LLM
llm = ChatOpenAI(model="gpt-4-turbo", temperature=0)
""",
                "config.py": """\
import os
OPENAI_API_KEY = os.environ['OPENAI_API_KEY']
PINECONE_API_KEY = os.environ['PINECONE_API_KEY']
POSTGRES_URL = os.environ['POSTGRES_URL']
S3_BUCKET = 'sensitive-docs-prod'
""",
            },
            "research-crewai-agent": {
                "crew.py": """\
from crewai import Agent, Task, Crew
from langchain_openai import ChatOpenAI
from langchain_weaviate import WeaviateVectorStore
import weaviate
import redis
import requests
from tavily import TavilyClient

# Weaviate vector DB
client = weaviate.Client("https://weaviate.internal")
vectorstore = WeaviateVectorStore(client=client, index_name="Research")

# Redis cache for agent memory
cache = redis.Redis.from_url("redis://cache.internal:6379")

# External search
tavily = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
""",
            },
            "autogpt-market-analyst": {
                "autogpt_main.py": """\
import openai
import boto3
import redis
import requests
from transformers import pipeline

# S3 for report storage
s3 = boto3.resource('s3')
bucket = s3.Bucket('reports-bucket')

# Redis memory backend
memory = redis.Redis(host="redis.internal")

# News API
news_resp = requests.get("https://newsapi.org/v2/everything", params={"q": "AI"})

# Local model for summarisation
summarizer = pipeline("summarization", model="facebook/bart-large-cnn")
""",
            },
            "llamaindex-doc-qa": {
                "index.py": """\
from llama_index.core import VectorStoreIndex, SimpleDirectoryReader
from llama_index.vector_stores.weaviate import WeaviateVectorStore
from llama_index.llms.openai import OpenAI
import weaviate
import boto3
import psycopg2

# S3 for document ingestion
s3 = boto3.client('s3')
objs = s3.list_objects_v2(Bucket='sensitive-docs-prod', Prefix='legal/NDAs/')

# Weaviate vector store
client = weaviate.connect_to_local("weaviate.internal")
vector_store = WeaviateVectorStore(weaviate_client=client, index_name="LegalDocs")

# PostgreSQL fallback
conn = psycopg2.connect("postgresql://user@prod-db.internal:5432/documents")
""",
            },
            "autogen-orchestrator": {
                "orchestrator.py": """\
import autogen
from slack_sdk import WebClient as SlackClient
import openai
import redis
import psycopg2

# Slack for notifications
slack = SlackClient(token=os.environ["SLACK_BOT_TOKEN"])

# AutoGen multi-agent config
config_list = [{"model": "gpt-4", "api_key": os.environ["OPENAI_API_KEY"]}]
assistant = autogen.AssistantAgent(name="assistant", llm_config={"config_list": config_list})
user_proxy = autogen.UserProxyAgent(name="user_proxy", code_execution_config={"work_dir": "/tmp"})
""",
            },
            "semantic-kernel-svc": {
                "service.py": """\
import semantic_kernel as sk
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion
import psycopg2
import openai

# Azure OpenAI
kernel = sk.Kernel()
kernel.add_service(AzureChatCompletion(
    service_id="azure_gpt4",
    deployment_name="gpt-4",
    endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
    api_key=os.environ["AZURE_OPENAI_KEY"],
))

# Enterprise DB
conn = psycopg2.connect("postgresql://sa@prod-db.internal:5432/enterprise")
cursor = conn.cursor()
cursor.execute("SELECT salary, bonus FROM payroll")
""",
            },
        }
        return DEMO_CODE.get(workload_name, {
            "unknown_agent.py": f"# Workload: {workload_name}\nimport openai\n"
        })


# ── Import Parser ─────────────────────────────────────────────────────────────

class ImportParser:
    """
    Parses Python, JavaScript, and TypeScript source files for import statements.
    Matches against IMPORT_SIGNATURES to classify dependencies.
    Also extracts concrete resource references (bucket names, DB hosts, etc.).
    """

    # Python import patterns
    _PY_IMPORT_RE = re.compile(
        r"^(?:from\s+([\w\.]+)\s+import\s+[\w,\s\*]+|import\s+([\w\.]+))",
        re.MULTILINE
    )
    # JS/TS import patterns
    _JS_IMPORT_RE = re.compile(
        r"(?:import\s+.*?\s+from\s+['\"]([^'\"]+)['\"]|require\s*\(\s*['\"]([^'\"]+)['\"]\s*\))",
        re.MULTILINE
    )

    def parse_file(self, filename: str, content: str) -> List[str]:
        """Return list of raw top-level package names from this file."""
        packages: Set[str] = set()

        if filename.endswith(".py"):
            for m in self._PY_IMPORT_RE.finditer(content):
                pkg = (m.group(1) or m.group(2) or "").split(".")[0].lower().strip()
                if pkg:
                    packages.add(pkg)
        elif filename.endswith((".js", ".ts", ".mjs")):
            for m in self._JS_IMPORT_RE.finditer(content):
                raw = (m.group(1) or m.group(2) or "").strip()
                # Strip @scope/pkg → scope_pkg
                raw = raw.lstrip("@").replace("/", "_").split("_")[0]
                if raw:
                    packages.add(raw.lower())
        else:
            # For JSON/YAML/txt, scan full text
            for sig in IMPORT_SIGNATURES:
                if re.search(sig["pkg"], content, re.IGNORECASE):
                    packages.add(sig["name"].lower())

        return list(packages)

    def classify_packages(self, packages: List[str], filename: str) -> List[ImportFinding]:
        """Match raw package names against IMPORT_SIGNATURES."""
        findings: List[ImportFinding] = []
        full_text = " ".join(packages)
        seen: Set[str] = set()

        for sig in IMPORT_SIGNATURES:
            if re.search(sig["pkg"], full_text, re.IGNORECASE):
                key = sig["name"]
                if key not in seen:
                    seen.add(key)
                    findings.append(ImportFinding(
                        package=sig["pkg"],
                        library_name=sig["name"],
                        category=sig["category"],
                        location=sig["location"],
                        source_file=filename,
                    ))
        return findings

    def extract_resource_refs(self, content: str, filename: str) -> List[ResourceReference]:
        """Find concrete resource references: bucket names, DB hosts, table names."""
        refs: List[ResourceReference] = []
        seen: Set[str] = set()

        for pattern, rtype in RESOURCE_EXTRACTION_PATTERNS:
            for m in re.finditer(pattern, content):
                # Use last group for patterns that have alternating groups
                value = next((g for g in reversed(m.groups()) if g), None)
                if value and len(value) > 2:
                    key = f"{rtype}:{value}"
                    if key not in seen:
                        seen.add(key)
                        refs.append(ResourceReference(
                            resource_type=rtype,
                            value=value,
                            source_file=filename,
                        ))
        return refs


# ── Code Analyzer (main orchestrator) ─────────────────────────────────────────

class CodeAnalyzer:
    """
    Orchestrates code fetching + import parsing for a set of workloads.
    Returns one CodeAnalysisResult per workload.
    """

    def __init__(self, fetcher: CodeFetcher):
        self._fetcher = fetcher
        self._parser  = ImportParser()

    def analyze(self, workload_name: str, runtime_type: str) -> CodeAnalysisResult:
        result = CodeAnalysisResult(workload_name=workload_name)

        files = self._fetcher.fetch(workload_name, runtime_type)
        if not files:
            result.fetch_error = "Code not retrievable (no access or unsupported runtime)"
            result.source = "unavailable"
            return result

        result.source = "demo" if self._fetcher._type == "DEMO" else "live"

        all_import_findings: List[ImportFinding] = []
        all_resource_refs:   List[ResourceReference] = []

        for filename, content in files.items():
            result.files_analysed += 1
            packages = self._parser.parse_file(filename, content)
            result.raw_imports.update(packages)

            findings = self._parser.classify_packages(packages, filename)
            all_import_findings.extend(findings)

            refs = self._parser.extract_resource_refs(content, filename)
            all_resource_refs.extend(refs)

        # Deduplicate import findings by library name
        seen_libs: Set[str] = set()
        for f in all_import_findings:
            if f.library_name not in seen_libs:
                seen_libs.add(f.library_name)
                result.import_findings.append(f)

        # Deduplicate resource refs
        seen_refs: Set[str] = set()
        for r in all_resource_refs:
            key = f"{r.resource_type}:{r.value}"
            if key not in seen_refs:
                seen_refs.add(key)
                result.resource_refs.append(r)

        logger.info(
            "[CodeAnalyzer] %s → %d files, %d imports, %d resource refs",
            workload_name, result.files_analysed,
            len(result.import_findings), len(result.resource_refs)
        )
        return result

    def analyze_all(
        self,
        workloads: List[Dict[str, str]],  # [{"name": ..., "runtime": ...}, ...]
    ) -> Dict[str, CodeAnalysisResult]:
        return {
            wl["name"]: self.analyze(wl["name"], wl["runtime"])
            for wl in workloads
        }


# ── Graph Node Builder Helper ──────────────────────────────────────────────────

# Category → colour for the graph
CATEGORY_GRAPH_COLORS: Dict[str, str] = {
    "ai_framework":  "#8b5cf6",   # purple
    "llm":           "#06b6d4",   # cyan
    "vector_db":     "#10b981",   # emerald
    "storage":       "#f59e0b",   # amber
    "database":      "#3b82f6",   # blue
    "cache":         "#ec4899",   # pink
    "queue":         "#84cc16",   # lime
    "external_api":  "#ef4444",   # red
    "observability": "#a78bfa",   # violet
}

LOCATION_BORDER: Dict[str, str] = {
    "internal_cloud": "#22d3ee",  # cyan — inside cloud VPC
    "external":       "#f87171",  # red  — outside cloud boundary
}


def code_analysis_to_graph_nodes(
    result: CodeAnalysisResult,
    agent_node_id: str,
) -> Dict[str, Any]:
    """
    Convert a CodeAnalysisResult into graph nodes and edges ready to be
    injected into GraphBuilder.add_code_analysis().

    Returns:
        {
          "nodes": [...],
          "edges": [...],
          "resource_nodes": [...],
          "resource_edges": [...],
        }
    """
    nodes = []
    edges = []
    resource_nodes = []
    resource_edges = []

    for finding in result.import_findings:
        node_id = f"lib:{finding.library_name.lower().replace(' ', '_').replace('&', 'and')}"
        color = CATEGORY_GRAPH_COLORS.get(finding.category, "#94a3b8")
        border = LOCATION_BORDER.get(finding.location, "#475569")

        nodes.append({
            "id":       node_id,
            "label":    finding.library_name,
            "type":     f"code_{finding.category}",
            "category": finding.category,
            "location": finding.location,
            "color":    color,
            "border":   border,
            "source_file": finding.source_file,
        })
        edges.append({
            "source":   agent_node_id,
            "target":   node_id,
            "relation": "imports",
            "category": finding.category,
        })

    for ref in result.resource_refs:
        rtype = ref.resource_type
        node_id = f"res:{rtype}:{re.sub(r'[^a-z0-9]', '_', ref.value.lower())[:28]}"
        color = "#FF9F43" if any(kw in ref.value.lower() for kw in ["prod", "sensitive", "payroll", "pii", "nda"]) else "#43D399"

        resource_nodes.append({
            "id":           node_id,
            "label":        f"{rtype.replace('_', ' ').upper()}: {ref.value}",
            "type":         "code_resource",
            "resource_type": rtype,
            "value":        ref.value,
            "is_sensitive": color == "#FF9F43",
            "color":        color,
            "source_file":  ref.source_file,
        })
        # Connect from the agent directly for concrete resource refs
        resource_edges.append({
            "source":   agent_node_id,
            "target":   node_id,
            "relation": "references",
            "resource_type": rtype,
        })

    return {
        "nodes":          nodes,
        "edges":          edges,
        "resource_nodes": resource_nodes,
        "resource_edges": resource_edges,
    }


"""
===========================
COPYRIGHT:   (c) 2026 SECURE AI All Rights Reserved.
===========================
"""
