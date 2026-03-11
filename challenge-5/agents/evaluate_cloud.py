"""
Evaluate agent responses by response ID using the v2 Azure AI Projects SDK.

This script demonstrates how to:
1. Create a Foundry Agent and generate responses
2. Evaluate the responses using response IDs (azure_ai_responses data source)
3. This pattern is useful for evaluating responses that have already been generated

Prerequisites:
- Challenge 0 and Challenge 1 completed
- Environment variables set from .env file

SDK Reference:
- https://github.com/Azure/azure-sdk-for-python/blob/main/sdk/ai/azure-ai-projects/samples/evaluations/
"""

import json
import os
import sys
import time
from pprint import pprint
from dotenv import load_dotenv

load_dotenv()

from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition, FunctionTool, Tool
from openai.types.responses.response_input_param import FunctionCallOutput, ResponseInputParam

# --- Configuration ---
endpoint = os.environ["AZURE_AI_PROJECT_ENDPOINT"]
model_deployment_name = os.environ.get("AZURE_AI_MODEL_DEPLOYMENT_NAME", "gpt-4.1")

AGENT_NAME = "AnomalyClassificationAgent-ResponseEval"

SYSTEM_PROMPT = """You are an Anomaly Classification Agent for a tire manufacturing factory.
Analyze telemetry anomalies and classify severity based on machine thresholds.
Use get_machine_data and get_thresholds tools to look up data, then classify anomalies."""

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
    description="Gets details about a specific machine.",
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
    description="Gets threshold values for a machine type.",
    strict=True,
)

tools: list[Tool] = [get_machine_data_tool, get_thresholds_tool]


# --- Mock tool implementations ---
def handle_tool_call(name: str, arguments: str) -> str:
    """Handle tool calls from the agent with mock data."""
    args = json.loads(arguments)

    if name == "get_machine_data":
        machines = {
            "machine-001": {"id": "machine-001", "name": "Tire Curing Press A1", "type": "tire_curing_press"},
            "machine-002": {"id": "machine-002", "name": "Tire Building Machine B1", "type": "tire_building_machine"},
        }
        return json.dumps(machines.get(args["machine_id"], {"error": "Not found"}))

    elif name == "get_thresholds":
        thresholds = {
            "tire_curing_press": [
                {"metric": "curing_temperature", "warningThreshold": 178, "criticalThreshold": 182},
                {"metric": "cycle_time", "warningThreshold": 14, "criticalThreshold": 16},
            ],
            "tire_building_machine": [
                {"metric": "drum_vibration", "warningThreshold": 3.0, "criticalThreshold": 4.5},
            ],
        }
        return json.dumps(thresholds.get(args["machine_type"], []))

    return json.dumps({"error": f"Unknown tool: {name}"})


# --- Main ---
print("=" * 60)
print("  Agent Response Evaluation (v2 SDK)")
print("=" * 60)

with (
    DefaultAzureCredential() as credential,
    AIProjectClient(endpoint=endpoint, credential=credential) as project_client,
    project_client.get_openai_client() as openai_client,
):

    # --- Step 1: Create Agent ---
    print("\n1. Creating agent...")

    agent = project_client.agents.create_version(
        agent_name=AGENT_NAME,
        definition=PromptAgentDefinition(
            model=model_deployment_name,
            instructions=SYSTEM_PROMPT,
            tools=tools,
        ),
    )
    print(f"   ✅ Agent created (name: {agent.name}, version: {agent.version})")

    # --- Step 2: Generate responses with tool handling ---
    print("\n2. Generating agent responses...")

    queries = [
        'Classify the following anomalies for machine-001: [{"metric": "curing_temperature", "value": 179.2}]',
        'Classify the following anomalies for machine-002: [{"metric": "drum_vibration", "value": 2.1}]',
    ]

    response_ids = []
    for i, query in enumerate(queries):
        print(f"   Running query {i + 1}/{len(queries)}...")

        response = openai_client.responses.create(
            input=query,
            extra_body={"agent_reference": {"name": agent.name, "type": "agent_reference"}},
        )

        # Handle function tool calls
        input_list: ResponseInputParam = []
        for item in response.output:
            if item.type == "function_call":
                result = handle_tool_call(item.name, item.arguments)
                input_list.append(
                    FunctionCallOutput(
                        type="function_call_output",
                        call_id=item.call_id,
                        output=result,
                    )
                )

        if input_list:
            response = openai_client.responses.create(
                input=input_list,
                previous_response_id=response.id,
                extra_body={"agent_reference": {"name": agent.name, "type": "agent_reference"}},
            )

        response_ids.append(response.id)
        print(f"   ✅ Response {response.id}: {response.output_text[:100]}...")

    # --- Step 3: Evaluate responses by ID ---
    print("\n3. Creating evaluation for agent responses...")

    data_source_config = {"type": "azure_ai_source", "scenario": "responses"}

    testing_criteria = [
        {
            "type": "azure_ai_evaluator",
            "name": "tool_call_accuracy",
            "evaluator_name": "builtin.tool_call_accuracy",
            "initialization_parameters": {"deployment_name": model_deployment_name},
        },
        {
            "type": "azure_ai_evaluator",
            "name": "task_adherence",
            "evaluator_name": "builtin.task_adherence",
            "initialization_parameters": {"deployment_name": model_deployment_name},
        },
        {
            "type": "azure_ai_evaluator",
            "name": "coherence",
            "evaluator_name": "builtin.coherence",
            "initialization_parameters": {"deployment_name": model_deployment_name},
        },
    ]

    eval_object = openai_client.evals.create(
        name="Anomaly Agent - Response Evaluation",
        data_source_config=data_source_config,  # type: ignore
        testing_criteria=testing_criteria,  # type: ignore
    )
    print(f"   ✅ Evaluation created (id: {eval_object.id})")

    # --- Step 4: Run evaluation with response IDs ---
    print("\n4. Running evaluation on collected responses...")

    data_source = {
        "type": "azure_ai_responses",
        "item_generation_params": {
            "type": "response_retrieval",
            "data_mapping": {"response_id": "{{item.resp_id}}"},
            "source": {
                "type": "file_content",
                "content": [{"item": {"resp_id": rid}} for rid in response_ids],
            },
        },
    }

    eval_run = openai_client.evals.runs.create(
        eval_id=eval_object.id,
        name="response-eval-run",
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
    print("  Response Evaluation Results")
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

    print("\n✅ Response evaluation complete!")
