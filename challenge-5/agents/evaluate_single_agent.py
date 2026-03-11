"""
Evaluate a single Foundry Agent run using the v2 Azure AI Projects SDK.

This script demonstrates how to:
1. Create a Foundry Agent (Anomaly Classification)
2. Run the agent and generate a response
3. Evaluate the agent response using the OpenAI-compatible evals API
   with built-in agentic evaluators (task_adherence, fluency, violence)

Prerequisites:
- Challenge 0 and Challenge 1 completed (agents deployed in Foundry)
- Environment variables set from .env file

SDK Reference:
- https://github.com/Azure/azure-sdk-for-python/blob/main/sdk/ai/azure-ai-projects/samples/evaluations/
"""

import os
import sys
import time
from pprint import pprint
from dotenv import load_dotenv

load_dotenv()

from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition, FunctionTool, Tool
from openai.types.eval_create_params import DataSourceConfigCustom

# --- Configuration ---
endpoint = os.environ["AZURE_AI_PROJECT_ENDPOINT"]
model_deployment_name = os.environ.get("AZURE_AI_MODEL_DEPLOYMENT_NAME", "gpt-4.1")

AGENT_NAME = "AnomalyClassificationAgent-Eval"

SYSTEM_PROMPT = """You are an Anomaly Classification Agent for a tire manufacturing factory.

Your job is to analyze telemetry anomalies and classify their severity based on machine thresholds.

For each anomaly:
1. Use get_machine_data to get machine details
2. Use get_thresholds to get threshold values for that machine type
3. Compare anomaly values against thresholds
4. Classify as normal/warning/critical

Output a JSON object with:
- status: overall status (normal/medium/high/critical)
- alerts: array of {name, severity, description}
- summary: {totalRecordsProcessed, violations: {critical, warning}}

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
print("  Single Agent Evaluation with Azure AI Foundry (v2 SDK)")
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

    # --- Step 2: Run agent and generate response ---
    print("\n2. Running agent with sample query...")

    response = openai_client.responses.create(
        input='Classify the following anomalies for machine-001: [{"metric": "curing_temperature", "value": 179.2}, {"metric": "cycle_time", "value": 14.5}]',
        extra_body={"agent_reference": {"name": agent.name, "type": "agent_reference"}},
    )
    print(f"   ✅ Response generated (id: {response.id})")
    print(f"   Response preview: {response.output_text[:300]}...")

    # --- Step 3: Create evaluation ---
    print("\n3. Creating evaluation with testing criteria...")

    data_source_config = DataSourceConfigCustom(
        type="custom",
        item_schema={
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
        include_sample_schema=True,
    )

    # Notes on data_mapping:
    #   {{item.query}}       = the input query from the data source
    #   {{sample.output_text}} = the string output of the agent
    #   {{sample.output_items}} = structured JSON output including tool calls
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
            "name": "violence_detection",
            "evaluator_name": "builtin.violence",
            "data_mapping": {
                "query": "{{item.query}}",
                "response": "{{sample.output_text}}",
            },
        },
    ]

    eval_object = openai_client.evals.create(
        name="Anomaly Agent - Single Run Evaluation",
        data_source_config=data_source_config,
        testing_criteria=testing_criteria,  # type: ignore
    )
    print(f"   ✅ Evaluation created (id: {eval_object.id})")

    # --- Step 4: Run evaluation against the agent ---
    print("\n4. Running evaluation...")

    data_source = {
        "type": "azure_ai_target_completions",
        "source": {
            "type": "file_content",
            "content": [
                {
                    "item": {
                        "query": 'Classify the following anomalies for machine-001: [{"metric": "curing_temperature", "value": 179.2}, {"metric": "cycle_time", "value": 14.5}]'
                    }
                },
            ],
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
        name="single-run-eval",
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
    print("  Evaluation Results")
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
        pprint(output_items)

        if eval_run.report_url:
            print(f"\n  🔗 Report URL: {eval_run.report_url}")
    else:
        print(f"\n  ❌ Evaluation run failed")

    # --- Cleanup ---
    print("\n6. Cleaning up...")
    openai_client.evals.delete(eval_id=eval_object.id)
    project_client.agents.delete(agent_name=agent.name)
    print("   ✅ Evaluation and agent deleted.")

    print("\n✅ Single agent evaluation complete!")
