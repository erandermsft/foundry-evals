"""
Set up continuous evaluation for production agent monitoring using the v2 SDK.

This script demonstrates how to:
1. Create a Foundry Agent
2. Set up a continuous evaluation rule that automatically evaluates agent responses
3. Generate some agent responses and observe automatic evaluation

Prerequisites:
- Challenge 0 completed (Azure resources deployed)
- Challenge 5 completed (evaluation understanding)
- Project managed identity must have "Azure AI User" role assigned

SDK Reference:
- https://github.com/Azure/azure-sdk-for-python/blob/main/sdk/ai/azure-ai-projects/samples/evaluations/
"""

import os
import time
from dotenv import load_dotenv

load_dotenv()

from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    PromptAgentDefinition,
    EvaluationRule,
    ContinuousEvaluationRuleAction,
    EvaluationRuleFilter,
    EvaluationRuleEventType,
)

# --- Configuration ---
endpoint = os.environ["AZURE_AI_PROJECT_ENDPOINT"]
model_deployment_name = os.environ.get("AZURE_AI_MODEL_DEPLOYMENT_NAME", "gpt-4.1")

AGENT_NAME = "AnomalyClassificationAgent-ContinuousEval"


# --- Main ---
print("=" * 60)
print("  Continuous Evaluation Setup (v2 SDK)")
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
            instructions="You are an Anomaly Classification Agent for a tire manufacturing factory. "
            "Analyze telemetry anomalies and classify their severity.",
        ),
    )
    print(f"   ✅ Agent created (name: {agent.name}, version: {agent.version})")

    # --- Step 2: Create evaluation definition ---
    print("\n2. Creating evaluation definition for continuous eval...")

    data_source_config = {"type": "azure_ai_source", "scenario": "responses"}

    testing_criteria = [
        {
            "type": "azure_ai_evaluator",
            "name": "violence_detection",
            "evaluator_name": "builtin.violence",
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
        name="Factory Agent - Continuous Evaluation",
        data_source_config=data_source_config,  # type: ignore
        testing_criteria=testing_criteria,  # type: ignore
    )
    print(f"   ✅ Evaluation created (id: {eval_object.id})")

    # --- Step 3: Create continuous evaluation rule ---
    print("\n3. Creating continuous evaluation rule...")

    continuous_eval_rule = project_client.evaluation_rules.create_or_update(
        id="factory-agent-continuous-eval",
        evaluation_rule=EvaluationRule(
            display_name="Factory Agent Continuous Evaluation",
            description="Automatically evaluates anomaly classification agent responses for quality and safety",
            action=ContinuousEvaluationRuleAction(
                eval_id=eval_object.id,
                max_hourly_runs=100,
            ),
            event_type=EvaluationRuleEventType.RESPONSE_COMPLETED,
            filter=EvaluationRuleFilter(agent_name=agent.name),
            enabled=True,
        ),
    )
    print(f"   ✅ Continuous eval rule created (id: {continuous_eval_rule.id})")

    # --- Step 4: Generate some agent responses ---
    print("\n4. Running agent queries to generate evaluation data...")

    test_queries = [
        'Classify the following anomalies for machine-001: [{"metric": "curing_temperature", "value": 179.2}]',
        'Classify the following anomalies for machine-002: [{"metric": "drum_vibration", "value": 2.1}]',
        'Classify the following anomalies for machine-005: [{"metric": "mixing_temperature", "value": 175}]',
        'What is the current status of machine-004?',
        'Classify the following anomalies for machine-001: [{"metric": "curing_temperature", "value": 183}]',
    ]

    for i, query in enumerate(test_queries):
        response = openai_client.responses.create(
            input=query,
            extra_body={"agent_reference": {"name": agent.name, "type": "agent_reference"}},
        )
        print(f"   [{i + 1}/{len(test_queries)}] Response: {response.output_text[:80]}...")
        time.sleep(2)

    # --- Step 5: Wait and check for evaluation runs ---
    print("\n5. Waiting for continuous evaluation runs...")

    MAX_CHECKS = 12
    for check in range(MAX_CHECKS):
        time.sleep(10)
        eval_run_list = openai_client.evals.runs.list(
            eval_id=eval_object.id,
            order="desc",
            limit=10,
        )

        if len(eval_run_list.data) > 0:
            eval_run_ids = [run.id for run in eval_run_list.data]
            print(f"   ✅ Found {len(eval_run_ids)} evaluation run(s): {', '.join(eval_run_ids[:3])}")

            # Get report URL from the latest run
            latest_run = eval_run_list.data[0]
            if latest_run.report_url:
                report_url = "/".join(latest_run.report_url.split("/")[:-2])
                print(f"\n  🔗 View evaluation results: {report_url}")
            break

        print(f"   ⏳ Check {check + 1}/{MAX_CHECKS}... waiting for evaluations")
    else:
        print("   ⚠️  No evaluation runs detected yet. They may appear shortly in the portal.")

    # --- Print monitoring guide ---
    print("\n" + "=" * 60)
    print("  Next Steps: Production Monitoring")
    print("=" * 60)
    print("""
  Your continuous evaluation rule is now active. Every time the
  agent generates a response, it will be automatically evaluated.

  To monitor results:
  1. Go to https://ai.azure.com
  2. Select your project
  3. Navigate to Observability > Monitoring
  4. View quality metrics over time

  To adjust the rule:
  - Change max_hourly_runs to control evaluation volume
  - Modify testing_criteria to add/remove evaluators
  - Set enabled=False to pause evaluation
""")

    # --- Cleanup note ---
    print("  ⚠️  Note: The continuous eval rule and evaluation are left active.")
    print(f"  To clean up, run:")
    print(f"    project_client.evaluation_rules.delete('{continuous_eval_rule.id}')")
    print(f"    openai_client.evals.delete(eval_id='{eval_object.id}')")
    print(f"    project_client.agents.delete(agent_name='{agent.name}')")

    print("\n✅ Continuous evaluation setup complete!")
