"""
=================================================================================
PROJECT:     Secure AI System
MODULE:      Agent Architecture Discovery Engine
FILE:        phosphorus_strategy.py
DESIGN PATTERN: Strategy — Abstract CloudConnector with concrete
             AWSConnector (boto3), GCPConnector (google-cloud SDK),
             and DemoConnector (rich simulated data).
DESCRIPTION: Strategy Pattern — Abstract CloudConnector with concrete
             AWSConnector (boto3), GCPConnector (google-cloud SDK),
             and DemoConnector (rich simulated data).
             Group 14 (Silicon) / Group 15 (Phosphorus) — semiconductor layer.
=================================================================================
"""

from __future__ import annotations

import logging
import os
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from argon_models import (
    CloudProvider, RuntimeType, Workload,
)

logger = logging.getLogger(__name__)


# ── Abstract Strategy ─────────────────────────────────────────────────────────

class CloudConnector(ABC):
    """
    Strategy interface for cloud provider connectors.
    All implementations must be READ-ONLY — no mutating API calls permitted.
    """

    @property
    @abstractmethod
    def provider(self) -> CloudProvider: ...

    @abstractmethod
    def list_workloads(self) -> List[Workload]:
        """Discover all compute workloads in the cloud account."""
        ...

    @abstractmethod
    def fetch_recent_logs(
        self,
        workload_name: str,
        hours: int = 24,
    ) -> List[Dict[str, Any]]:
        """Fetch recent log events for a given workload (read-only)."""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if credentials are present and the SDK can connect."""
        ...


# ── AWS Connector (Strategy Concrete A) ───────────────────────────────────────

class AWSConnector(CloudConnector):
    """
    Read-only AWS connector using boto3.
    Scans: EC2, Lambda, ECS, EKS, SageMaker endpoints.
    Rate-limited with exponential back-off.
    Requires env vars: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_DEFAULT_REGION
    or an IAM role with ReadOnlyAccess.
    """

    _BACKOFF_BASE: float = 0.5
    _MAX_RETRIES:  int   = 3

    def __init__(self, region: str = "us-east-1", credentials: Optional[Dict[str, str]] = None):
        self._region = region
        self._credentials = credentials or {}
        self._clients: Dict[str, Any] = {}

    @property
    def provider(self) -> CloudProvider:
        return CloudProvider.AWS

    def is_available(self) -> bool:
        try:
            import boto3  # noqa: F401
            sts = self._get_client("sts")
            sts.get_caller_identity()
            return True
        except Exception as exc:
            logger.debug("AWS connector unavailable: %s", exc)
            return False

    def _get_client(self, service: str):
        if service not in self._clients:
            import boto3
            session_params = {"region_name": self._region}
            
            # Inject dynamic credentials if provided
            if self._credentials.get("aws_access_key"):
                session_params["aws_access_key_id"] = self._credentials["aws_access_key"]
            if self._credentials.get("aws_secret_key"):
                session_params["aws_secret_access_key"] = self._credentials["aws_secret_key"]
            if self._credentials.get("aws_session_token"):
                session_params["aws_session_token"] = self._credentials["aws_session_token"]
                
            self._clients[service] = boto3.client(service, **session_params)
        return self._clients[service]

    def _retry(self, fn, *args, **kwargs):
        for attempt in range(self._MAX_RETRIES):
            try:
                return fn(*args, **kwargs)
            except Exception as exc:
                if attempt == self._MAX_RETRIES - 1:
                    raise
                wait = self._BACKOFF_BASE * (2 ** attempt)
                logger.warning("AWS API retry %d after %.1fs: %s", attempt + 1, wait, exc)
                time.sleep(wait)

    # ── Workload Discovery ─────────────────────────────────────────────────

    def list_workloads(self) -> List[Workload]:
        workloads: List[Workload] = []
        try:
            workloads += self._list_ec2_instances()
        except Exception as e:
            logger.warning("EC2 scan failed: %s", e)
        try:
            workloads += self._list_lambda_functions()
        except Exception as e:
            logger.warning("Lambda scan failed: %s", e)
        try:
            workloads += self._list_ecs_tasks()
        except Exception as e:
            logger.warning("ECS scan failed: %s", e)
        try:
            workloads += self._list_eks_clusters()
        except Exception as e:
            logger.warning("EKS scan failed: %s", e)
        try:
            workloads += self._list_sagemaker_endpoints()
        except Exception as e:
            logger.warning("SageMaker scan failed: %s", e)
        try:
            workloads += self._list_batch_jobs()
        except Exception as e:
            logger.warning("AWS Batch scan failed: %s", e)
        return workloads

    def _list_batch_jobs(self) -> List[Workload]:
        batch = self._get_client("batch")
        # We look for RUNNING jobs in the default queue or a broad range
        # Note: listing all jobs across all queues is complex, we start with a common pattern
        result = []
        try:
            queues = batch.describe_job_queues().get("jobQueues", [])
            for q in queues:
                q_arn = q["jobQueueArn"]
                for status in ["RUNNING", "STARTING", "RUNNABLE"]:
                    jobs = batch.list_jobs(jobQueue=q_arn, jobStatus=status).get("jobSummaryList", [])
                    for j in jobs:
                        result.append(Workload(
                            name=j["jobName"],
                            provider=CloudProvider.AWS,
                            runtime_type=RuntimeType.BATCH,
                            region=self._region,
                            raw_metadata={"job_id": j["jobId"], "status": j["status"]},
                        ))
        except Exception as e:
            logger.debug("AWS Batch detailed scan failed: %s", e)
        return result

    def _list_ec2_instances(self) -> List[Workload]:
        ec2 = self._get_client("ec2")
        resp = self._retry(ec2.describe_instances, Filters=[{"Name": "instance-state-name", "Values": ["running"]}])
        result = []
        for reservation in resp.get("Reservations", []):
            for inst in reservation.get("Instances", []):
                tags = {t["Key"]: t["Value"] for t in inst.get("Tags", [])}
                result.append(Workload(
                    name=tags.get("Name", inst["InstanceId"]),
                    provider=CloudProvider.AWS,
                    runtime_type=RuntimeType.EC2,
                    region=self._region,
                    image=inst.get("ImageId"),
                    tags=tags,
                    raw_metadata={"instance_id": inst["InstanceId"], "type": inst.get("InstanceType")},
                ))
        return result

    def _list_lambda_functions(self) -> List[Workload]:
        lmb = self._get_client("lambda")
        paginator = lmb.get_paginator("list_functions")
        result = []
        for page in paginator.paginate():
            for fn in page.get("Functions", []):
                env = fn.get("Environment", {}).get("Variables", {})
                result.append(Workload(
                    name=fn["FunctionName"],
                    provider=CloudProvider.AWS,
                    runtime_type=RuntimeType.LAMBDA,
                    region=self._region,
                    image=fn.get("Layers", [{}])[0].get("Arn") if fn.get("Layers") else None,
                    env_vars=env,
                    raw_metadata={"runtime": fn.get("Runtime"), "handler": fn.get("Handler"), "memory": fn.get("MemorySize")},
                ))
        return result

    def _list_ecs_tasks(self) -> List[Workload]:
        ecs = self._get_client("ecs")
        clusters = self._retry(ecs.list_clusters).get("clusterArns", [])
        result = []
        for cluster_arn in clusters:
            task_arns = self._retry(ecs.list_tasks, cluster=cluster_arn, desiredStatus="RUNNING").get("taskArns", [])
            if not task_arns:
                continue
            tasks = self._retry(ecs.describe_tasks, cluster=cluster_arn, tasks=task_arns).get("tasks", [])
            for task in tasks:
                for ctr in task.get("containers", []):
                    result.append(Workload(
                        name=ctr.get("name", "ecs-container"),
                        provider=CloudProvider.AWS,
                        runtime_type=RuntimeType.ECS,
                        region=self._region,
                        image=ctr.get("image"),
                        raw_metadata={"cluster": cluster_arn, "task_arn": task.get("taskArn")},
                    ))
        return result

    def _list_eks_clusters(self) -> List[Workload]:
        eks = self._get_client("eks")
        cluster_names = self._retry(eks.list_clusters).get("clusters", [])
        result = []
        for name in cluster_names:
            result.append(Workload(
                name=name,
                provider=CloudProvider.AWS,
                runtime_type=RuntimeType.EKS,
                region=self._region,
                raw_metadata={"cluster_name": name},
            ))
        return result

    def _list_sagemaker_endpoints(self) -> List[Workload]:
        sm = self._get_client("sagemaker")
        endpoints = self._retry(sm.list_endpoints, StatusEquals="InService").get("Endpoints", [])
        result = []
        for ep in endpoints:
            result.append(Workload(
                name=ep["EndpointName"],
                provider=CloudProvider.AWS,
                runtime_type=RuntimeType.SAGEMAKER,
                region=self._region,
                raw_metadata={"endpoint_arn": ep.get("EndpointArn"), "status": ep.get("EndpointStatus")},
            ))
        return result

    # ── Log Fetching (read-only) ───────────────────────────────────────────

    def fetch_recent_logs(self, workload_name: str, hours: int = 24) -> List[Dict[str, Any]]:
        try:
            import boto3
            logs = self._get_client("logs")
            end_ms   = int(time.time() * 1000)
            start_ms = end_ms - (hours * 3600 * 1000)
            groups = logs.describe_log_groups(logGroupNamePrefix=f"/aws/lambda/{workload_name}").get("logGroups", [])
            events = []
            for grp in groups[:3]:
                try:
                    resp = logs.filter_log_events(
                        logGroupName=grp["logGroupName"],
                        startTime=start_ms,
                        endTime=end_ms,
                        limit=500,
                    )
                    events.extend(resp.get("events", []))
                except Exception:
                    pass
            return events
        except Exception as exc:
            logger.debug("CloudWatch fetch failed for %s: %s", workload_name, exc)
            return []


# ── GCP Connector (Strategy Concrete B) ───────────────────────────────────────

class GCPConnector(CloudConnector):
    """
    Read-only GCP connector using google-cloud client libraries.
    Scans: Cloud Run services, Compute Engine instances.
    Requires GOOGLE_APPLICATION_CREDENTIALS env var or ADC.
    """

    def __init__(self, project_id: Optional[str] = None, credentials: Optional[Dict[str, str]] = None):
        self._project = project_id or os.getenv("GCP_PROJECT_ID", "")
        self._creds_data = credentials.get("gcp_service_account") if credentials else None
        self._credentials = None
        
        if self._creds_data:
            import json
            from google.oauth2 import service_account
            try:
                info = json.loads(self._creds_data)
                self._credentials = service_account.Credentials.from_service_account_info(info)
                if not self._project:
                    self._project = info.get("project_id", "")
            except Exception as e:
                logger.error("Failed to parse GCP service account JSON: %s", e)

    @property
    def provider(self) -> CloudProvider:
        return CloudProvider.GCP

    def is_available(self) -> bool:
        try:
            from google.cloud import run_v2  # noqa: F401
            return bool(self._project) and (self._credentials is not None or bool(os.getenv("GOOGLE_APPLICATION_CREDENTIALS")))
        except Exception as exc:
            logger.debug("GCP connector unavailable: %s", exc)
            return False

    def list_workloads(self) -> List[Workload]:
        workloads = []
        try:
            workloads += self._list_cloud_run_services()
        except Exception as e:
            logger.warning("Cloud Run scan failed: %s", e)
        try:
            workloads += self._list_compute_instances()
        except Exception as e:
            logger.warning("Compute Engine scan failed: %s", e)
        return workloads

    def _list_cloud_run_services(self) -> List[Workload]:
        from google.cloud import run_v2
        client = run_v2.ServicesClient(credentials=self._credentials)
        result = []
        for svc in client.list_services(parent=f"projects/{self._project}/locations/-"):
            env = {e.name: e.value for e in svc.template.containers[0].env} if svc.template.containers else {}
            result.append(Workload(
                name=svc.name.split("/")[-1],
                provider=CloudProvider.GCP,
                runtime_type=RuntimeType.CLOUD_RUN,
                region=svc.name.split("/")[3] if "/" in svc.name else None,
                image=svc.template.containers[0].image if svc.template.containers else None,
                env_vars=env,
                raw_metadata={"uri": svc.uri, "generation": svc.generation},
            ))
        return result

    def _list_compute_instances(self) -> List[Workload]:
        from google.cloud import compute_v1
        client = compute_v1.InstancesClient(credentials=self._credentials)
        result = []
        for agg in client.aggregated_list(project=self._project):
            _, instances_scoped = agg
            for inst in instances_scoped.instances:
                labels = dict(inst.labels)
                result.append(Workload(
                    name=inst.name,
                    provider=CloudProvider.GCP,
                    runtime_type=RuntimeType.COMPUTE_ENGINE,
                    labels=list(labels.keys()),
                    tags=labels,
                    raw_metadata={"status": inst.status, "zone": inst.zone},
                ))
        return result

    def fetch_recent_logs(self, workload_name: str, hours: int = 24) -> List[Dict[str, Any]]:
        try:
            from google.cloud import logging as gcp_logging
            client = gcp_logging.Client(project=self._project, credentials=self._credentials)
            end_ts   = time.time()
            start_ts = end_ts - (hours * 3600)
            filter_str = (
                f'resource.labels.service_name="{workload_name}" '
                f'timestamp>="{_ts_to_iso(start_ts)}" '
                f'timestamp<="{_ts_to_iso(end_ts)}"'
            )
            entries = []
            for entry in client.list_entries(filter_=filter_str, max_results=500):
                entries.append({"message": str(entry.payload), "timestamp": str(entry.timestamp)})
            return entries
        except Exception as exc:
            logger.debug("GCP Logging fetch failed for %s: %s", workload_name, exc)
            return []


# ── Demo Connector (Strategy Concrete C — Fallback) ───────────────────────────

class DemoConnector(CloudConnector):
    """
    Rich simulated connector. Provides realistic workload data
    when no live cloud credentials are available.
    Always available.
    """

    @property
    def provider(self) -> CloudProvider:
        return CloudProvider.DEMO

    def is_available(self) -> bool:
        return True

    def list_workloads(self) -> List[Workload]:
        return [
            Workload(
                name="customer-support-agent",
                provider=CloudProvider.DEMO,
                runtime_type=RuntimeType.LAMBDA,
                region="us-east-1",
                image="langchain/langchain:0.2",
                env_vars={
                    "OPENAI_API_KEY": "sk-****",
                    "LANGCHAIN_TRACING_V2": "true",
                    "PINECONE_API_KEY": "****",
                    "POSTGRES_URL": "postgresql://prod-db.internal:5432/customers",
                },
                tags={"Team": "CX", "Environment": "production", "Agent": "true"},
            ),
            Workload(
                name="research-crewai-agent",
                provider=CloudProvider.DEMO,
                runtime_type=RuntimeType.EKS,
                region="us-west-2",
                image="crewai/crewai:latest",
                env_vars={
                    "CREWAI_VERBOSE": "true",
                    "OPENAI_API_KEY": "sk-****",
                    "REDIS_URL": "redis://cache.internal:6379",
                    "WEAVIATE_URL": "https://weaviate.internal",
                },
                tags={"Team": "Research", "Environment": "production", "Agent": "true"},
            ),
            Workload(
                name="autogpt-market-analyst",
                provider=CloudProvider.DEMO,
                runtime_type=RuntimeType.EC2,
                region="eu-west-1",
                image="significantgravitas/autogpt:v0.5",
                env_vars={
                    "OPENAI_API_KEY": "sk-****",
                    "MEMORY_BACKEND": "redis",
                    "REDIS_HOST": "redis.internal",
                    "ALLOWLISTED_PLUGINS": "web_search,news_api",
                },
                tags={"Team": "Trading", "Environment": "production"},
            ),
            Workload(
                name="llamaindex-doc-qa",
                provider=CloudProvider.DEMO,
                runtime_type=RuntimeType.CLOUD_RUN,
                region="us-central1",
                image="llamaindex/llama-index:0.10",
                env_vars={
                    "OPENAI_API_KEY": "sk-****",
                    "S3_BUCKET": "sensitive-docs-prod",
                    "WEAVIATE_URL": "https://weaviate.internal",
                },
                tags={"Team": "Legal", "Environment": "production"},
            ),
            Workload(
                name="autogen-orchestrator",
                provider=CloudProvider.DEMO,
                runtime_type=RuntimeType.ECS,
                region="us-east-1",
                image="pyautogen/autogen:0.2",
                env_vars={
                    "OPENAI_API_KEY": "sk-****",
                    "AUTOGEN_USE_DOCKER": "false",
                    "SLACK_BOT_TOKEN": "xoxb-****",
                },
                tags={"Team": "Ops", "Environment": "staging"},
            ),
            Workload(
                name="semantic-kernel-svc",
                provider=CloudProvider.DEMO,
                runtime_type=RuntimeType.SAGEMAKER,
                region="ap-southeast-1",
                image="mcr.microsoft.com/semantic-kernel:latest",
                env_vars={
                    "AZURE_OPENAI_KEY": "****",
                    "POSTGRES_URL": "postgresql://prod-db.internal:5432/enterprise",
                },
                tags={"Team": "Enterprise", "Environment": "production"},
            ),
        ]

    def fetch_recent_logs(self, workload_name: str, hours: int = 24) -> List[Dict[str, Any]]:
        """Return realistic simulated log events for pattern analysis."""
        _demo_logs: Dict[str, List[Dict[str, Any]]] = {
            "customer-support-agent": [
                {"message": "GET s3://sensitive-docs-prod/customer_pii.csv HTTP 200", "level": "INFO"},
                {"message": "Pinecone query: namespace=customer-embeddings vectors=10", "level": "INFO"},
                {"message": "POST https://api.openai.com/v1/chat/completions 200", "level": "INFO"},
                {"message": "SELECT * FROM customers WHERE id=$1 — pg: prod-db", "level": "DEBUG"},
                {"message": "S3 GetObject: s3://sensitive-docs-prod/contracts/ 200", "level": "WARN"},
            ],
            "research-crewai-agent": [
                {"message": "Weaviate GraphQL query: objects {Customer} limit=50", "level": "INFO"},
                {"message": "GET https://api.tavily.com/search q=market trends 200", "level": "INFO"},
                {"message": "REDIS SET cache:research:key TTL=3600", "level": "DEBUG"},
                {"message": "POST https://api.openai.com/v1/chat/completions 200", "level": "INFO"},
            ],
            "autogpt-market-analyst": [
                {"message": "Web search: GET https://newsapi.org/v2/everything 200", "level": "INFO"},
                {"message": "GET https://finance.yahoo.com/quote/AAPL 200", "level": "INFO"},
                {"message": "REDIS SET memory:autogpt:context TTL=86400", "level": "DEBUG"},
                {"message": "S3 PutObject: s3://reports-bucket/market_analysis.json 200", "level": "INFO"},
                {"message": "POST https://api.openai.com/v1/chat/completions 429 rate-limit", "level": "ERROR"},
            ],
            "llamaindex-doc-qa": [
                {"message": "S3 GetObject: s3://sensitive-docs-prod/legal/NDAs/ 200", "level": "INFO"},
                {"message": "Weaviate upsert: collection=LegalDocs vectors=150", "level": "INFO"},
                {"message": "POST https://api.openai.com/v1/embeddings 200", "level": "INFO"},
                {"message": "SELECT content FROM documents — pg not connected, fallback", "level": "WARN"},
            ],
            "autogen-orchestrator": [
                {"message": "Slack API POST /api/chat.postMessage 200", "level": "INFO"},
                {"message": "POST https://api.openai.com/v1/chat/completions 200", "level": "INFO"},
                {"message": "Spawned sub-agent: code_executor", "level": "INFO"},
                {"message": "Spawned sub-agent: web_researcher", "level": "INFO"},
                {"message": "Sub-agent excessive call count: 87 in 60s", "level": "WARN"},
            ],
            "semantic-kernel-svc": [
                {"message": "SELECT * FROM enterprise.employees — pg: prod-db", "level": "INFO"},
                {"message": "SELECT salary, bonus FROM payroll — pg: prod-db", "level": "WARN"},
                {"message": "POST https://openai.azure.com/openai/deployments/gpt-4 200", "level": "INFO"},
            ],
        }
        return _demo_logs.get(workload_name, [
            {"message": f"[{workload_name}] No significant activity in last {hours}h", "level": "INFO"}
        ])


# ── Connector Factory ──────────────────────────────────────────────────────────

class ConnectorFactory:
    """
    Selects and returns the appropriate CloudConnector strategy.
    Automatically falls back to DemoConnector when live credentials are absent.
    """

    @staticmethod
    def create(
        provider: CloudProvider,
        region: str = "us-east-1",
        gcp_project: Optional[str] = None,
        credentials: Optional[Dict[str, str]] = None,
    ) -> CloudConnector:
        """
        Creates the appropriate CloudConnector for the requested provider.
        Returns the connector even if credentials aren't currently verified,
        allowing the UI to check status via connector.is_available().
        """
        if provider == CloudProvider.AWS:
            return AWSConnector(region=region, credentials=credentials)
            
        if provider == CloudProvider.GCP:
            return GCPConnector(project_id=gcp_project, credentials=credentials)

        # No fallback to DemoConnector permitted
        raise ValueError(f"Provider {provider} not supported or requires live credentials.")


# ── Utilities ─────────────────────────────────────────────────────────────────

def _ts_to_iso(ts: float) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


"""
===========================
COPYRIGHT:   (c) 2026 SECURE AI All Rights Reserved.
===========================
"""
