import requests
import json

# 1. Generate the exact same 8,000-word document
def generate_massive_document() -> str:
    base_paragraphs = [
        "The legacy authentication module relies on a centralized LDAP server located in the us-east-1 datacenter. This server handles approximately 15,000 requests per second during peak hours, which frequently causes timeout errors for downstream microservices. The current implementation uses synchronous blocking I/O, which exacerbates the thread pool exhaustion issues observed in the Java-based API gateway.",
        "Database sharding was implemented in 2019 using a hash-based routing algorithm. However, the hash function does not distribute keys evenly, leading to severe hotspots on shards 3 and 7. These shards currently hold 40% of the total data volume, causing write latency to spike above 500ms during end-of-month reporting cycles. The DBA team has attempted to rebalance the shards manually, but the process requires a 4-hour maintenance window.",
        "The message queue infrastructure is built on RabbitMQ 3.8.12. We have observed persistent memory leaks in the consumer nodes when processing payloads larger than 2MB. The current workaround is to restart the consumer pods every 6 hours via a Kubernetes CronJob. This introduces a risk of message duplication if the consumer crashes mid-transaction, as the acknowledgment logic is not idempotent.",
        "Security compliance requires all PII data to be encrypted at rest using AES-256-GCM. The current key management system rotates keys every 90 days, but the application cache does not invalidate old keys immediately. This results in a 15-minute window where decryption failures occur, leading to a 2% drop in successful user logins during rotation periods.",
        "The CI/CD pipeline takes approximately 45 minutes to complete a full build and test cycle. The bottleneck is the integration test suite, which spins up a full Docker Compose environment for every pull request. Parallelizing the tests has been discussed, but the shared state in the PostgreSQL test database causes race conditions when multiple test runners execute simultaneously."
    ]
    doc = ""
    target_chars = 40000
    while len(doc) < target_chars:
        for i, para in enumerate(base_paragraphs):
            doc += f"[SECTION {len(doc)//1000}] {para} "
    return doc[:target_chars]

doc = generate_massive_document()

# 2. The "Naive" Prompt (What you'd use without Agent Contracts)
naive_prompt = f"""
Read this document and extract the top 3 critical technical issues. 
Output your response as JSON.

DOCUMENT:
{doc}
"""

print("🚀 SENDING RAW PROMPT TO OLLAMA (NO HARNESS)...")
print("(Watch how it fails at JSON formatting and context retention)\n")

# 3. Raw HTTP Request
response = requests.post(
    "http://localhost:11434/api/generate",
    json={
        "model": "qwen2.5:3b",
        "prompt": naive_prompt,
        "stream": False,
        "options": {"num_predict": 512}
    }
)

raw_output = response.json().get("response", "")

print("=" * 60)
print("RAW MODEL OUTPUT:")
print("=" * 60)
print(raw_output)
print("=" * 60)

# 4. Try to parse it as JSON (It will likely fail)
print("\n🔍 ATTEMPTING TO PARSE AS JSON...")
try:
    parsed = json.loads(raw_output)
    print("✅ Surprisingly, it parsed! (Rare for a 3B model)")
except json.JSONDecodeError as e:
    print(f"❌ JSON PARSE FAILED: {e}")
    print("This is why you need the harness to enforce Pydantic contracts.")