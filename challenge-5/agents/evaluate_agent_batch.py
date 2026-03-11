"""
Batch evaluation of Foundry Agents using the v2 Azure AI Projects SDK.

This script demonstrates how to:
1. Create a Foundry Agent with function tools
2. Run evaluation with multiple queries using an uploaded dataset
3. Use built-in evaluators (quality, safety, agentic)
4. View results via the report URL

Prerequisites:
- Challenge 0 and Challenge 1 completed
- Environment variables set from .env file

SDK Reference:
- https://github.com/Azure/azure-sdk-for-python/blob/main/sdk/ai/azure-ai-projects/samples/evaluations/
"""

import os
import sys
import time
from datetime import datetime
from pprint import pprint
from dotenv import load_dotenv

load_dotenv()

from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition, FunctionTool, Tool, DatasetVersion
from openai.types.eval_create_params import DataSourceConfigCustom
from openai.types.evals.create_eval_jsonl_run_data_source_param import (
    CreateEvalJSONLRunDataSourceParam,
    SourceFileID,
)

# --- Configuration ---
endpoint = os.environ["AZURE_AI_PROJECT_ENDPOINT"]
model_deployment_name = os.environ.get("AZURE_AI_MODEL_DEPLOYMENT_NAME", "gpt-4.1")

AGENT_NAME = "AnomalyClassificationAgent-BatchEval"

SYSTEM_PROMPT = """You are an Anomaly Classification Agent for a tire manufacturing factory.
Analyze telemetry anomalies and classify severity based on machine thresholds.
Use get_machine_data and get_thresholds tools, then output JSON with status, alerts, and summary.
Then provide a human-readable summary."""

# --- Define function tools ---
get_machine_data_tool = FunctionTool(
    name="get_machine_data",
    parameters={
        "type": "object",
        "properties": {
            "machine_id": {"type": "string", "description": "The ID of the machine to look up"},
        },
        "required": ["machine_id"],
        "additionalProperties": False,
    },
    description="Gets details about a specific machine including type, status, and operating hours.",
    strict=True,
)

get_thresholds_tool = FunctionTool(
    name="get_thresholds",
    parameters={
        "type": "object",
        "properties": {
            "machine_type": {"type": "string", "description": "The machine type to get thresholds for"},
        },
        "required": ["machine_type"],
        "additionalProperties": False,
    },
    description="Gets threshold values (warning and critical) for metrics of a given machine type.",
    strict=True,
)

tools: list[Tool] = [get_machine_data_tool, get_thresholds_tool]


# --- Main ---
print("=" * 60)
print("  Batch Agent Evaluation (v2 SDK)")
print("=" * 60)

with (
    DefaultAzureCredential() as credential,
    AIProjectClient(endpoint=endpoint, credential=credential) as project_client,
    project_client.get_openai_client() as openai_client,
):

    # --- Step 1: Create Agent ---
    print("\n1. Creating Anomaly Classification Agent...")

    agent = project_client.agents.create_version(
        agent_name=AGENT_NAME,
        definition=PromptAgentDefinition(
            model=model_deployment_name,
            instructions=SYSTEM_PROMPT,
            tools=tools,
        ),
    )
    print(f"   ✅ Agent created (name: {agent.name}, version: {agent.version})")

    # --- Step 2: Upload evaluation dataset ---
    print("\n2. Uploading evaluation dataset...")

    data_file = os.path.join(os.path.dirname(__file__), "..", "data", "evaluation_dataset.jsonl")
    if not os.path.exists(data_file):
        print(f"   ❌ Dataset not found at {data_file}")
        sys.exit(1)

    dataset: DatasetVersion = project_client.datasets.upload_file(
        name=f"anomaly-eval-batch-{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
        version="1",
        file_path=data_file,
    )
    print(f"   ✅ Dataset uploaded (id: {dataset.id})")

    # --- Step 3: Create evaluation with testing criteria ---
    print("\n3. Creating evaluation...")

    data_source_config = DataSourceConfigCustom(
        type="custom",
        item_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "ground_truth": {"type": "string"},
                "context": {"type": "string"},
            },
            "required": ["query"],
        },
        include_sample_schema=True,
    )

    testing_criteria = [
        {
            "type": "azure_ai_evaluator",
            "name": "task_adherence",
            "evaluator_name": "builtin.task_adherence",
            "initialization_parameters": {"deployment_name": model_deployment_name},
            "data_mapping": {
                "query": "{{item.query}}",
                "response": "{{sample.output_items}}",
            },
        },
        {
            "type": "azure_ai_evaluator",
            "name": "tool_call_accuracy",
            "evaluator_name": "builtin.tool_call_accuracy",
            "initialization_parameters": {"deployment_name": model_deployment_name},
            "data_mapping": {
                "query": "{{item.query}}",
                "response": "{{sample.output_items}}",
            },
        },
        {
            "type": "azure_ai_evaluator",
            "name": "fluency",
            "evaluator_name": "builtin.fluency",
            "initialization_parameters": {"deployment_name": model_deployment_name},
            "data_mapping": {
                "query": "{{item.query}}",
                "response": "{{sample.output_text}}",
            },
        },
        {
            "type": "azure_ai_evaluator",
            "name": "coherence",
            "evaluator_name": "builtin.coherence",
            "initialization_parameters": {"deployment_name": model_deployment_name},
            "data_mapping": {
                "query": "{{item.query}}",
                "response": "{{sample.output_text}}",
            },
        },
        {
            "type": "azure_ai_evaluator",
            "name": "violence",
            "evaluator_name": "builtin.violence",
            "data_mapping": {
                "query": "{{item.query}}",
                "response": "{{sample.output_text}}",
            },
        },
        {
            "type": "azure_ai_evaluator",
            "name": "f1_score",
            "evaluator_name": "builtin.f1_score",
            "data_mapping": {
                "response": "{{sample.output_text}}",
                "ground_truth": "{{item.ground_truth}}",
            },
        },
    ]

    eval_object = openai_client.evals.create(
        name="Anomaly Agent - Batch Evaluation",
        data_source_config=data_source_config,
        testing_criteria=testing_criteria,  # type: ignore
    )
    print(f"   ✅ Evaluation created (id: {eval_object.id})")

    # --- Step 4: Create evaluation run targeting the agent ---
    print("\n4. Running evaluation against agent with uploaded dataset...")

    data_source = {
        "type": "azure_ai_target_completions",
        "source": {
            "type": "file_id",
            "id": dataset.id,
        },
        "input_messages": {
            "type": "template",
            "template": [
                {"type": "message", "role": "user", "content": {"type": "input_text", "text": "{{item.query}}"}}
            ],
        },
        "target": {
            "type": "azure_ai_agent",
            "name": agent.name,
            "version": agent.version,
        },
    }

    eval_run = openai_client.evals.runs.create(
        eval_id=eval_object.id,
        name="batch-eval-run",
        metadata={"scenario": "anomaly-classification-batch", "agent": AGENT_NAME},
        data_source=data_source,  # type: ignore
    )
    print(f"   ✅ Evaluation run created (id: {eval_run.id})")

    # --- Step 5: Wait for completion ---
    print("\n5. Waiting for evaluation to complete...")

    while eval_run.status not in ("completed", "failed"):
        eval_run = openai_client.evals.runs.retrieve(
            run_id=eval_run.id, eval_id=eval_object.id
        )
        print(f"   ⏳ Status: {eval_run.status}")
        time.sleep(5)

    # --- Step 6: Display results ---
    print("\n" + "=" * 60)
    print("  Batch Evaluation Results")
    print("=" * 60)

    if eval_run.status == "completed":
        print(f"\n  ✅ Result Counts: {eval_run.result_counts}")

        output_items = list(
            openai_client.evals.runs.output_items.list(
                run_id=eval_run.id, eval_id=eval_object.id
            )
        )
        print(f"\n  📊 Output Items ({len(output_items)} total):")
        print(f"  {'-' * 50}")
        for i, item in enumerate(output_items[:5]):  # Show first 5
            print(f"\n  Row {i + 1}:")
            pprint(item)

        if eval_run.report_url:
            print(f"\n  🔗 Report URL: {eval_run.report_url}")
    else:
        print(f"\n  ❌ Evaluation run failed")

    # --- Cleanup ---
    print("\n6. Cleaning up...")
    openai_client.evals.delete(eval_id=eval_object.id)
    project_client.datasets.delete(name=dataset.name, version=dataset.version)
    project_client.agents.delete(agent_name=agent.name)
    print("   ✅ Evaluation, dataset, and agent deleted.")

    print("\n✅ Batch evaluation complete!")
