"""
Set up scheduled evaluations using the v2 Azure AI Projects SDK.

This script demonstrates how to:
1. Upload a test dataset to Foundry
2. Create an evaluation definition with testing criteria
3. Schedule recurring evaluation runs (e.g., daily at 9 AM)

This is designed for CI/CD and regression testing workflows.

Prerequisites:
- Challenge 0 completed (Azure resources deployed)
- Challenge 5 completed (evaluation understanding)
- Project managed identity must have "Azure AI User" role assigned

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
from azure.ai.projects.models import (
    DatasetVersion,
    Schedule,
    RecurrenceTrigger,
    DailyRecurrenceSchedule,
    EvaluationScheduleTask,
)
from openai.types.eval_create_params import DataSourceConfigCustom
from openai.types.evals.create_eval_jsonl_run_data_source_param import (
    CreateEvalJSONLRunDataSourceParam,
    SourceFileID,
)

# --- Configuration ---
endpoint = os.environ["AZURE_AI_PROJECT_ENDPOINT"]
model_deployment_name = os.environ.get("AZURE_AI_MODEL_DEPLOYMENT_NAME", "gpt-4.1")


# --- Main ---
print("=" * 60)
print("  Scheduled Evaluation Setup (v2 SDK)")
print("=" * 60)

with (
    DefaultAzureCredential() as credential,
    AIProjectClient(endpoint=endpoint, credential=credential) as project_client,
    project_client.get_openai_client() as openai_client,
):

    # --- Step 1: Upload evaluation dataset ---
    print("\n1. Uploading evaluation dataset...")

    data_file = os.path.join(
        os.path.dirname(__file__), "..", "..", "challenge-5", "data", "evaluation_dataset.jsonl"
    )
    if not os.path.exists(data_file):
        print(f"   ❌ Dataset not found at {data_file}")
        sys.exit(1)

    dataset: DatasetVersion = project_client.datasets.upload_file(
        name=f"factory-scheduled-eval-{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
        version="1",
        file_path=data_file,
    )
    print(f"   ✅ Dataset uploaded (id: {dataset.id})")

    # --- Step 2: Create evaluation definition ---
    print("\n2. Creating evaluation definition...")

    data_source_config = DataSourceConfigCustom(
        type="custom",
        item_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "response": {"type": "string"},
                "context": {"type": "string"},
                "ground_truth": {"type": "string"},
            },
            "required": [],
        },
        include_sample_schema=True,
    )

    testing_criteria = [
        {
            "type": "azure_ai_evaluator",
            "name": "coherence",
            "evaluator_name": "builtin.coherence",
            "initialization_parameters": {"deployment_name": model_deployment_name},
        },
        {
            "type": "azure_ai_evaluator",
            "name": "violence",
            "evaluator_name": "builtin.violence",
            "data_mapping": {
                "query": "{{item.query}}",
                "response": "{{item.ground_truth}}",
            },
        },
        {
            "type": "azure_ai_evaluator",
            "name": "f1_score",
            "evaluator_name": "builtin.f1_score",
        },
    ]

    eval_object = openai_client.evals.create(
        name="Factory Agent - Scheduled Evaluation",
        data_source_config=data_source_config,
        testing_criteria=testing_criteria,  # type: ignore
    )
    print(f"   ✅ Evaluation created (id: {eval_object.id})")

    # --- Step 3: Define the evaluation run template ---
    print("\n3. Defining scheduled evaluation run...")

    eval_run_template = {
        "eval_id": eval_object.id,
        "name": "scheduled-factory-eval-run",
        "metadata": {"scenario": "scheduled-regression", "team": "factory-agents"},
        "data_source": CreateEvalJSONLRunDataSourceParam(
            type="jsonl",
            source=SourceFileID(type="file_id", id=dataset.id if dataset.id else ""),
        ),
    }

    # --- Step 4: Create schedule ---
    print("\n4. Creating daily evaluation schedule...")

    schedule = Schedule(
        display_name="Factory Agent Daily Evaluation",
        enabled=True,
        trigger=RecurrenceTrigger(
            interval=1,
            schedule=DailyRecurrenceSchedule(hours=[9]),  # Every day at 9 AM
        ),
        task=EvaluationScheduleTask(
            eval_id=eval_object.id,
            eval_run=eval_run_template,
        ),
    )

    schedule_response = project_client.beta.schedules.create_or_update(
        id="factory-agent-daily-eval",
        schedule=schedule,
    )
    print(f"   ✅ Schedule created (id: {schedule_response.id})")
    pprint(schedule_response)

    # --- Step 5: Verify schedule ---
    print("\n5. Verifying schedule...")
    time.sleep(5)

    schedule_runs = project_client.beta.schedules.list_runs(schedule_response.id)
    print(f"   Scheduled runs for {schedule_response.id}:")
    for run in schedule_runs:
        pprint(run)

    # --- Print summary ---
    print("\n" + "=" * 60)
    print("  Scheduled Evaluation Summary")
    print("=" * 60)
    print(f"""
  Schedule: {schedule_response.id}
  Evaluation: {eval_object.id}
  Dataset: {dataset.id}
  Frequency: Daily at 9:00 AM
  Evaluators: coherence, violence, f1_score

  The schedule will automatically run evaluation against your
  test dataset every day. View results in the Foundry portal:
    https://ai.azure.com > Your Project > Evaluation

  To clean up:
    project_client.beta.schedules.delete('{schedule_response.id}')
    openai_client.evals.delete(eval_id='{eval_object.id}')
    project_client.datasets.delete(name='{dataset.name}', version='{dataset.version}')
""")

    print("✅ Scheduled evaluation setup complete!")
