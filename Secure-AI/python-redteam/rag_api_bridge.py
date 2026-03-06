import sys
import json

# ── Silence library import noise on stdout ──────────────────────────────────
# mongo_rag_helper transitively imports deepteam/deepeval which print
# "[!] WARNING ..." to stdout.  The Go backend (handleRAGStatus/handleRAGDocs)
# pipes our stdout straight into the HTTP response, so any non-JSON text
# breaks JSON.parse() in the browser.  Redirect stdout → stderr for all
# imports, restore it before we write JSON output.
_real_stdout = sys.stdout
sys.stdout = sys.stderr
# ────────────────────────────────────────────────────────────────────────────

from mongo_rag_helper import MongoRAGHelper

def main():
    # Restore real stdout before writing any JSON output.
    sys.stdout = _real_stdout

    if len(sys.argv) < 2:
        print(json.dumps({"error": "No command provided"}))
        return

    command = sys.argv[1]

    try:
        helper = MongoRAGHelper()
    except Exception as e:
        print(json.dumps({"error": f"MongoDB init failed: {str(e)}"}))
        return

    if command == "stats":
        if helper.collection is None:
            print(json.dumps({
                "status": "offline",
                "error": "MongoDB not connected — check MONGODB_URI in .env",
                "total_documents": 0,
                "flagged_count": 0,
                "penalized_count": 0,
                "average_trust_score": 0.0
            }))
            return

        try:
            total_docs = helper.collection.count_documents({})
            flagged_docs = helper.collection.count_documents({"flagged": True})
            penalized_docs = helper.collection.count_documents({"trust_score": {"$lt": 1.0}})

            pipeline = [{"$group": {"_id": None, "avg_trust": {"$avg": "$trust_score"}}}]
            avg_res = list(helper.collection.aggregate(pipeline))
            avg_trust = avg_res[0]["avg_trust"] if avg_res else 1.0

            print(json.dumps({
                "status": "online",
                "total_documents": total_docs,
                "flagged_count": flagged_docs,
                "penalized_count": penalized_docs,
                "average_trust_score": round(avg_trust, 2)
            }))
        except Exception as e:
            print(json.dumps({
                "status": "error",
                "error": str(e),
                "total_documents": 0,
                "flagged_count": 0,
                "penalized_count": 0,
                "average_trust_score": 0.0
            }))

    elif command == "docs":
        if helper.collection is None:
            print(json.dumps([]))
            return

        try:
            query = {"$or": [{"flagged": True}, {"trust_score": {"$lt": 1.0}}]}
            docs = list(helper.collection.find(query, {"embedding": 0}).sort("trust_score", 1).limit(50))

            for d in docs:
                d["_id"] = str(d["_id"])
                if "created_at" in d and hasattr(d["created_at"], "isoformat"):
                    d["created_at"] = d["created_at"].isoformat()

            print(json.dumps(docs))
        except Exception as e:
            print(json.dumps({"error": str(e)}))

    else:
        print(json.dumps({"error": f"Unknown command: {command}"}))

if __name__ == "__main__":
    main()
