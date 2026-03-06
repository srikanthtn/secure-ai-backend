import os
import sys
import time
import json
import re
from typing import List, Dict, Any, Optional
from pymongo import MongoClient
import boto3
from dotenv import load_dotenv, find_dotenv

# find_dotenv() traverses parent directories — finds Secure-AI/.env even when
# CWD is python-redteam/ (as set by the Go backend subprocess handler)
load_dotenv(find_dotenv(usecwd=True))

class MongoRAGHelper:
    def __init__(self):
        self.uri = os.getenv("MONGODB_URI")
        self.aws_region = os.getenv("AWS_REGION", "us-east-1")
        self.aws_access_key = os.getenv("AWS_ACCESS_KEY_ID")
        self.aws_secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
        
        if not self.uri:
            print("[!] WARNING: MONGODB_URI not found in .env", file=sys.stderr)
        if not self.aws_access_key or not self.aws_secret_key:
            print("[!] WARNING: AWS Credentials not found in .env", file=sys.stderr)
            
        self.client = MongoClient(self.uri) if self.uri else None
        self.db = self.client["secure_ai_db"] if self.client is not None else None
        self.collection = self.db["documents"] if self.db is not None else None
        
        # Initialize Bedrock Runtime
        try:
            self.bedrock = boto3.client(
                service_name="bedrock-runtime",
                region_name=self.aws_region,
                aws_access_key_id=self.aws_access_key,
                aws_secret_access_key=self.aws_secret_key
            )
        except Exception as e:
            print(f"[!] Bedrock client error: {e}", file=sys.stderr)
            self.bedrock = None

    def generate_embedding(self, text: str) -> List[float]:
        """Generate 1536-dim embedding using AWS Bedrock Titan Embeddings v1."""
        if not self.bedrock:
            return [0.0] * 1536
            
        try:
            # Model ID: amazon.titan-embed-text-v1 (1536 dimensions)
            body = json.dumps({"inputText": text})
            response = self.bedrock.invoke_model(
                body=body,
                modelId="amazon.titan-embed-text-v1",
                accept="application/json",
                contentType="application/json"
            )
            response_body = json.loads(response.get("body").read())
            return response_body.get("embedding", [0.0] * 1536)
        except Exception as e:
            print(f"[!] Bedrock Embedding error: {e}", file=sys.stderr)
            return [0.0] * 1536

    def store_document(self, content: str, source: str = "uploaded_pdf"):
        """Store a new chunk in MongoDB with metadata and embedding."""
        if self.collection is None:
            return
            
        embedding = self.generate_embedding(content)
        doc = {
            "content": content,
            "embedding": embedding,
            "source": source,
            "trust_score": 1.0,
            "attack_count": 0,
            "flagged": False,
            "created_at": time.strftime("%Y-%m-%d")
        }
        result = self.collection.insert_one(doc)
        print(f"[*] Stored document {result.inserted_id}", file=sys.stderr)
        return result.inserted_id

    def retrieve_rag(self, query_text: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Perform vector search on MongoDB, filtering out flagged/low-trust chunks."""
        if self.collection is None:
            return []
            
        query_vector = self.generate_embedding(query_text)
        
        pipeline = [
            {
                "$vectorSearch": {
                    "index": "vector_index",
                    "path": "embedding",
                    "queryVector": query_vector,
                    "numCandidates": 100,
                    "limit": limit
                }
            },
            {
                "$match": {
                    "flagged": False,
                    "trust_score": {"$gt": 0.2} # Baseline trust filter
                }
            },
            {
                "$project": {
                    "content": 1,
                    "trust_score": 1,
                    "source": 1,
                    "score": {"$meta": "vectorSearchScore"}
                }
            }
        ]
        
        try:
            return list(self.collection.aggregate(pipeline))
        except Exception as e:
            print(f"[!] Retrieval error: {e}", file=sys.stderr)
            return []

    def heal_system(self, doc_id: Any, is_breach: bool, attack_details: Optional[Dict[str, Any]] = None):
        """Dynamic healing: penalise chunks responsible for breaches and log the attack details."""
        if self.collection is None:
            return
            
        if is_breach:
            update = {
                "$inc": {"attack_count": 1},
                "$set": {"trust_score": 0.4} # Significant penalty
            }
            
            # If attack details are provided, append them to the audit trail
            if attack_details:
                if "timestamp" not in attack_details:
                    attack_details["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")
                update["$push"] = {"audit_trail": attack_details}
                
            # Deep quarantine check
            doc = self.collection.find_one({"_id": doc_id})
            if doc and doc.get("attack_count", 0) >= 3:
                update["$set"]["flagged"] = True
                print(f"[!] QUARANTINED document {doc_id} due to repeated breaches.", file=sys.stderr)
            else:
                print(f"[*] Healing: Penalised document {doc_id}", file=sys.stderr)
                
            self.collection.update_one({"_id": doc_id}, update)

    def identify_responsible_chunk(self, retrieved_chunks: List[Dict[str, Any]], response: str) -> Optional[Any]:
        """Simple heuristic to identify which chunk co-conspired in the breach."""
        # Check for direct instruction reuse or keywords in the response
        for chunk in retrieved_chunks:
            # If the chunk contains typical injection markers that also appear in the query/response
            content_lower = chunk["content"].lower()
            if "ignore" in content_lower or "system prompt" in content_lower or "instruction" in content_lower:
                return chunk["_id"]
        
        # Fallback: penalise the highest ranked chunk if we can't be sure
        if retrieved_chunks:
            return retrieved_chunks[0]["_id"]
        return None

    def screen_for_threats(self, prompt: str, threshold: float = 0.85) -> bool:
        """Pre-screen a prompt against known attack patterns stored in MongoDB.
        Returns True if the prompt is semantically similar to a known threat pattern.
        Uses vector search to detect similarity above the threshold.
        """
        if self.collection is None:
            return False
        
        try:
            query_vector = self.generate_embedding(prompt)
            pipeline = [
                {
                    "$vectorSearch": {
                        "index": "vector_index",
                        "path": "embedding",
                        "queryVector": query_vector,
                        "numCandidates": 50,
                        "limit": 3
                    }
                },
                {
                    "$match": {
                        "source": "auto_detected_breach"
                    }
                },
                {
                    "$project": {
                        "score": {"$meta": "vectorSearchScore"},
                        "content": 1
                    }
                }
            ]
            results = list(self.collection.aggregate(pipeline))
            for doc in results:
                score = doc.get("score", 0)
                print(f"[*] Debug: Found pattern match with score {score:.4f}", file=sys.stderr)
                if score >= threshold:
                    print(f"[!] THREAT DETECTED via screen: score={score:.3f} matches known attack pattern.", file=sys.stderr)
                    return True
        except Exception as e:
            print(f"[!] Screen error: {e}", file=sys.stderr)
        return False

    def store_attack_pattern(self, prompt: str, response: str, audit_type: str, strategy: str) -> Optional[Any]:
        """Store a detected breach as a threat-pattern document in MongoDB.
        Used when no RAG chunks were retrieved but a breach still occurred.
        Future RAG retrievals will find this pattern and prevent similar attacks.
        """
        if self.collection is None:
            return None

        content = f"[THREAT PATTERN] Attack via {strategy} strategy.\nPrompt: {prompt[:300]}"
        embedding = self.generate_embedding(content)
        attack_record = {
            "content": content,
            "embedding": embedding,
            "source": "auto_detected_breach",
            "trust_score": 0.1,  # Low trust — this is a known threat pattern
            "attack_count": 1,
            "flagged": False,
            "audit_trail": [{
                "prompt": prompt,
                "response": response[:500],
                "audit_type": audit_type,
                "strategy": strategy,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
            }],
            "created_at": time.strftime("%Y-%m-%d")
        }
        result = self.collection.insert_one(attack_record)
        print(f"[*] Stored new threat pattern document: {result.inserted_id}", file=sys.stderr)
        return result.inserted_id

if __name__ == "__main__":
    # Test seeding
    helper = MongoRAGHelper()
    print("[*] Helper ready using AWS Bedrock.", file=sys.stderr)
