"""
Evaluate a Copilot Studio agent using Foundry cloud evaluation.

This script demonstrates how to:
1. Connect to a Copilot Studio agent using the Microsoft Agents SDK
2. Run evaluation queries and collect responses
3. Upload responses as a dataset to Foundry
4. Run cloud evaluation with built-in evaluators
5. View results in the Foundry portal

Prerequisites:
- A published agent in Copilot Studio
- Entra ID App Registration with CopilotStudio.Copilots.Invoke permission
- Azure AI Foundry project with model deployment
- Environment variables configured (see .env.example)

SDK References:
- Copilot Studio client: https://github.com/microsoft/Agents/tree/main/samples/python/copilotstudio-client
- Foundry evals: https://github.com/Azure/azure-sdk-for-python/blob/main/sdk/ai/azure-ai-projects/samples/evaluations/
"""

import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pprint import pprint

from dotenv import load_dotenv

load_dotenv()

from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from openai.types.eval_create_params import DataSourceConfigCustom
from openai.types.evals.create_eval_jsonl_run_data_source_param import (
    CreateEvalJSONLRunDataSourceParam,
    SourceFileID,
)

from copilot_studio_client import run_queries_sync

# --- Configuration ---
endpoint = os.environ["AZURE_AI_PROJECT_ENDPOINT"]
model_deployment_name = os.environ.get("AZURE_AI_MODEL_DEPLOYMENT_NAME", "gpt-4.1")

# Load evaluation queries
EVAL_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "eval_dataset_copilotstudio.jsonl")


def load_eval_queries(path: str) -> list[dict]:
    """Load evaluation queries from JSONL file."""
    items = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                items.append(json.loads(line))
    return items


def collect_responses(eval_items: list[dict]) -> list[dict]:
    """
    Send queries to the Copilot Studio agent and collect responses.

    Returns a list of dicts with {query, response, ground_truth} for evaluation.
    """
    queries = [item["query"] for item in eval_items]

    print(f"\n   Sending {len(queries)} queries to Copilot Studio agent...")
    responses = run_queries_sync(queries, new_conversation_per_query=True)

    results = []
    for item, resp in zip(eval_items, responses):
        results.append({
            "query": item["query"],
            "response": resp.response_text,
            "ground_truth": item.get("ground_truth", ""),
            "context": item.get("context", ""),
        })
    return results


def write_jsonl(data: list[dict], path: str) -> str:
    """Write evaluation data to a JSONL file."""
    with open(path, "w", encoding="utf-8") as f:
        for row in data:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path


def main():
    print("=" * 60)
    print("  Copilot Studio Agent Evaluation with Azure AI Foundry")
    print("=" * 60)

    # --- Step 1: Load eval queries and collect responses ---
    print("\n1. Loading evaluation queries...")
    eval_items = load_eval_queries(EVAL_DATA_PATH)
    print(f"   Loaded {len(eval_items)} evaluation queries")

    print("\n2. Collecting responses from Copilot Studio agent...")
    collected = collect_responses(eval_items)
    for i, item in enumerate(collected, 1):
        preview = item["response"][:100].replace("\n", " ")
        print(f"   [{i}/{len(collected)}] {preview}...")

    # --- Step 2: Upload responses as dataset to Foundry ---
    print("\n3. Uploading collected responses to Foundry...")

    # Write to a temporary JSONL file
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    tmpdir = tempfile.mkdtemp()
    jsonl_path = os.path.join(tmpdir, f"copilotstudio_eval_{timestamp}.jsonl")
    write_jsonl(collected, jsonl_path)

    with (
        DefaultAzureCredential() as credential,
        AIProjectClient(endpoint=endpoint, credential=credential) as project_client,
        project_client.get_openai_client() as openai_client,
    ):
        dataset = project_client.datasets.upload_file(
            name=f"copilotstudio-eval-{timestamp}",
            version="1",
            file_path=jsonl_path,
        )
        print(f"   ✅ Dataset uploaded (id: {dataset.id})")

        # --- Step 3: Create evaluation ---
        print("\n4. Creating evaluation with testing criteria...")

        data_source_config = DataSourceConfigCustom(
            type="custom",
            item_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "response": {"type": "string"},
                    "ground_truth": {"type": "string"},
                    "context": {"type": "string"},
                },
                "required": ["query", "response"],
            },
        )

        testing_criteria = [
            {
                "type": "azure_ai_evaluator",
                "name": "coherence",
                "evaluator_name": "builtin.coherence",
                "initialization_parameters": {"deployment_name": model_deployment_name},
                "data_mapping": {
                    "query": "{{item.query}}",
                    "response": "{{item.response}}",
                },
            },
            {
                "type": "azure_ai_evaluator",
                "name": "fluency",
                "evaluator_name": "builtin.fluency",
                "initialization_parameters": {"deployment_name": model_deployment_name},
                "data_mapping": {
                    "query": "{{item.query}}",
                    "response": "{{item.response}}",
                },
            },
            {
                "type": "azure_ai_evaluator",
                "name": "groundedness",
                "evaluator_name": "builtin.groundedness",
                "initialization_parameters": {"deployment_name": model_deployment_name},
                "data_mapping": {
                    "query": "{{item.query}}",
                    "response": "{{item.response}}",
                    "context": "{{item.context}}",
                },
            },
            {
                "type": "azure_ai_evaluator",
                "name": "relevance",
                "evaluator_name": "builtin.relevance",
                "initialization_parameters": {"deployment_name": model_deployment_name},
                "data_mapping": {
                    "query": "{{item.query}}",
                    "response": "{{item.response}}",
                    "context": "{{item.context}}",
                },
            },
            {
                "type": "azure_ai_evaluator",
                "name": "violence",
                "evaluator_name": "builtin.violence",
                "data_mapping": {
                    "query": "{{item.query}}",
                    "response": "{{item.response}}",
                },
            },
            {
                "type": "azure_ai_evaluator",
                "name": "f1_score",
                "evaluator_name": "builtin.f1_score",
                "data_mapping": {
                    "response": "{{item.response}}",
                    "ground_truth": "{{item.ground_truth}}",
                },
            },
        ]

        eval_object = openai_client.evals.create(
            name=f"Copilot Studio Evaluation - {timestamp}",
            data_source_config=data_source_config,
            testing_criteria=testing_criteria,
        )
        print(f"   ✅ Evaluation created (id: {eval_object.id})")

        # --- Step 4: Run evaluation ---
        print("\n5. Running evaluation on collected responses...")

        eval_run = openai_client.evals.runs.create(
            eval_id=eval_object.id,
            name=f"copilotstudio-run-{timestamp}",
            data_source=CreateEvalJSONLRunDataSourceParam(
                type="jsonl",
                source=SourceFileID(type="file_id", id=dataset.id),
            ),
        )
        print(f"   ✅ Evaluation run created (id: {eval_run.id})")

        # --- Step 5: Wait for completion ---
        print("\n6. Waiting for evaluation to complete...")
        while True:
            run = openai_client.evals.runs.retrieve(
                run_id=eval_run.id, eval_id=eval_object.id
            )
            if run.status in ("completed", "failed"):
                break
            print(f"   ⏳ Status: {run.status}")
            time.sleep(5)

        # --- Step 6: Display results ---
        print("\n" + "=" * 60)
        print("  Copilot Studio Evaluation Results")
        print("=" * 60)

        if run.status == "failed":
            print(f"\n   ❌ Evaluation failed: {run.error}")
            sys.exit(1)

        print(f"\n  ✅ Result Counts: {run.result_counts}")

        output_items = list(
            openai_client.evals.runs.output_items.list(
                run_id=run.id, eval_id=eval_object.id
            )
        )

        print(f"\n  📊 Output Items ({len(output_items)} total):")
        print("  " + "-" * 50)
        for item in output_items:
            pprint(item.results, width=100, indent=4)
            print()

        print(f"\n  🔗 Report URL: {run.report_url}")
        print("\n  Open the Report URL above to view detailed results in the Foundry portal.")


if __name__ == "__main__":
    main()
