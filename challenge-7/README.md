# Challenge 7: Evaluate a Copilot Studio Agent with Azure AI Foundry

Welcome to Challenge 7!

In this challenge, you'll learn how to evaluate a **Microsoft Copilot Studio** agent using **Azure AI Foundry** cloud evaluation. You'll connect to a published Copilot Studio agent, collect responses to a batch of evaluation queries, and run Foundry cloud evaluation on the results using built-in evaluators.

**Expected duration**: 45 min

**Prerequisites**: 
- [Challenge 0](https://github.com/microsoft/agentic-factory-hack/blob/main/challenge-0/README.md) successfully completed  
- [Challenge 5](../challenge-5/README.md) successfully completed
- A **published agent** in Microsoft Copilot Studio
- An **Entra ID App Registration** with `CopilotStudio.Copilots.Invoke` delegated permission

## 🎯 Objective

The goals for this challenge are:

- Connect to a **Copilot Studio agent** using the Microsoft Agents SDK
- Run **batch evaluation queries** against the agent and collect responses
- Upload collected responses to Foundry and run **cloud evaluation** with built-in evaluators
- Analyze results in the **Foundry portal**

## 🧭 Context and Background

### Why Evaluate Copilot Studio Agents?

Copilot Studio makes it easy to build conversational agents with a low-code experience. But how do you verify that your agent answers correctly, stays grounded in your knowledge sources, and maintains quality over time?

By connecting Copilot Studio to Azure AI Foundry evaluation, you get:

- **Quantitative quality metrics**: coherence, fluency, relevance, groundedness
- **Safety evaluation**: automated checks for harmful content
- **NLP metrics**: F1 score against ground truth answers
- **Centralized reporting**: results visible in the Foundry portal alongside your other agent evaluations

### Architecture

```
┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│  Evaluation       │     │  Copilot Studio  │     │  Azure AI        │
│  Queries (JSONL)  │────▶│  Agent           │────▶│  Foundry         │
│                   │     │  (via SDK)       │     │  Cloud Eval      │
└──────────────────┘     └──────────────────┘     └──────────────────┘
        │                        │                        │
        │  1. Load queries       │  2. Collect responses  │  3. Evaluate
        │                        │                        │
        ▼                        ▼                        ▼
   eval_dataset          copilot_studio           evals.create()
   _copilotstudio.jsonl  _client.py               evals.runs.create()
```

The key insight: Copilot Studio agents don't run inside Foundry Agent Service, so we can't use `azure_ai_target_completions`. Instead, we:

1. **Collect responses** from the Copilot Studio agent using the Microsoft Agents SDK
2. **Upload responses** as a JSONL dataset to Foundry
3. **Run cloud evaluation** on the uploaded dataset using built-in evaluators

### The Microsoft Agents SDK

The [Microsoft Agents SDK](https://github.com/microsoft/Agents) provides a Python client for interacting with Copilot Studio agents programmatically:

```python
from microsoft.agents.copilotstudio.client import CopilotClient
from microsoft.agents.copilotstudio.client.models import ConnectionSettings

settings = ConnectionSettings(
    environment_id="your-environment-id",
    agent_identifier="your-agent-schema-name",
)
client = CopilotClient(settings, token)

# Start a conversation
conversation_id = await client.start_conversation()

# Send a query and collect responses
async for activity in client.ask_question("What is the status of machine M-001?", conversation_id):
    if activity.type == "message":
        print(activity.text)
```

Authentication uses **MSAL** with an Entra ID App Registration that has the `CopilotStudio.Copilots.Invoke` delegated permission.

## ✅ Tasks

### Task 1: Configure Prerequisites

#### Task 1.1: Install dependencies

```bash
# Navigate to the challenge directory
cd challenge-7

# Install dependencies
uv sync
```

Verify the installation:

```bash
uv sync && uv run python -c "from microsoft.agents.copilotstudio.client import CopilotClient; print('✅ Copilot Studio client installed')"
```

#### Task 1.2: Set up Entra ID App Registration

You need an App Registration with the `CopilotStudio.Copilots.Invoke` delegated permission:

1. Go to [Entra ID > App registrations](https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade)
2. Click **New registration**
3. Name: `copilot-studio-eval` (or similar)
4. Supported account types: **Single tenant**
5. Redirect URI: `http://localhost` (Mobile and desktop applications)
6. After creation, go to **API permissions > Add a permission**
7. Select **APIs my organization uses** > search `CopilotStudio`
8. Add the `CopilotStudio.Copilots.Invoke` delegated permission
9. Click **Grant admin consent**

> [!IMPORTANT]
> The App Registration needs admin consent for the `CopilotStudio.Copilots.Invoke` permission. If you don't have admin rights, ask your tenant admin to grant consent.

#### Task 1.3: Configure environment variables

Create a `.env` file in the `challenge-7` directory:

```env
# Azure AI Foundry
AZURE_AI_PROJECT_ENDPOINT=https://<your-account>.services.ai.azure.com/api/projects/<your-project>
AZURE_AI_MODEL_DEPLOYMENT_NAME=gpt-4.1

# Copilot Studio agent (from Settings > Advanced > Metadata)
COPILOTSTUDIOAGENT__ENVIRONMENTID=<your-power-platform-environment-id>
COPILOTSTUDIOAGENT__SCHEMANAME=<your-agent-schema-name>
COPILOTSTUDIOAGENT__TENANTID=<your-tenant-id>

# Your app registration (from Task 1.2, with CopilotStudio.Copilots.Invoke permission)
EVAL_CLIENT_APP_ID=<your-app-registration-client-id>
```

To find the Copilot Studio values, open your agent in **Copilot Studio** > **Settings** > **Advanced** > **Metadata**.

For publishing, this repository intentionally avoids including a screenshot of that page because it can expose tenant-specific identifiers. Capture your own screenshot locally if you want one for personal notes.

- **Environment ID** → `COPILOTSTUDIOAGENT__ENVIRONMENTID`
- **Tenant ID** → `COPILOTSTUDIOAGENT__TENANTID`
- **Schema name** → `COPILOTSTUDIOAGENT__SCHEMANAME`

The `EVAL_CLIENT_APP_ID` is the Application (client) ID of the **app registration you created in Task 1.2** — this is NOT the "Agent app ID" shown in Copilot Studio.

> [!WARNING]
> Do not use the **Agent app ID** from Copilot Studio Advanced as `EVAL_CLIENT_APP_ID`. That is the agent's own identity and does not have `https://api.powerplatform.com` API permissions. You need a separate app registration with the `CopilotStudio.Copilots.Invoke` delegated permission.

---

### Task 2: Collect Responses from Copilot Studio

#### Task 2.1: Review the Copilot Studio client wrapper

Examine [agents/copilot_studio_client.py](./agents/copilot_studio_client.py).

Key concepts:
- `create_copilot_client()` creates a `CopilotClient` using MSAL interactive authentication
- `run_queries()` sends a batch of queries and collects responses
- Each query starts a **new conversation** to ensure independent evaluation
- Responses are returned as `CopilotStudioResponse` dataclass objects

#### Task 2.2: Review the evaluation dataset

Examine [data/eval_dataset_copilotstudio.jsonl](./data/eval_dataset_copilotstudio.jsonl).

Each line contains:
- `query`: The question to send to the Copilot Studio agent
- `ground_truth`: The expected answer for NLP metrics (F1 score)
- `context`: Additional context for groundedness evaluation

> [!TIP]
> Customize these queries to match your specific Copilot Studio agent's domain and knowledge sources. The provided dataset is tailored to the tire manufacturing predictive maintenance scenario.

---

### Task 3: Run Foundry Cloud Evaluation

#### Task 3.1: Review the evaluation script

Examine [agents/evaluate_copilot_studio.py](./agents/evaluate_copilot_studio.py).

The script follows this workflow:
1. **Load** evaluation queries from `eval_dataset_copilotstudio.jsonl`
2. **Collect** responses from the Copilot Studio agent via the SDK  
3. **Upload** the collected responses as a dataset to Foundry
4. **Create** an evaluation with 6 testing criteria:

| Evaluator | What it measures |
|-----------|------------------|
| `builtin.coherence` | Is the response well-structured and logical? |
| `builtin.fluency` | Is the response well-written? |
| `builtin.groundedness` | Is the response grounded in the provided context? |
| `builtin.relevance` | Is the response relevant to the query? |
| `builtin.violence` | Safety check for harmful content |
| `builtin.f1_score` | Token-level overlap with ground truth |

5. **Run** the evaluation and poll for completion
6. **Display** results and report URL

#### Task 3.2: Run the evaluation

```bash
python agents/evaluate_copilot_studio.py
```

> [!NOTE]
> The script will open a browser window for MSAL interactive authentication the first time you run it. Sign in with an account that has access to the Copilot Studio environment.

<details>
<summary>You should see output similar to this:</summary>

```
============================================================
  Copilot Studio Agent Evaluation with Azure AI Foundry
============================================================

1. Loading evaluation queries...
   Loaded 10 evaluation queries

2. Collecting responses from Copilot Studio agent...
   Sending 10 queries to Copilot Studio agent...
   [1/10] Machine M-001 is reporting unusually high vibration...
   [2/10] Recommended maintenance steps: 1) Isolate the hydr...
   ...

3. Uploading collected responses to Foundry...
   ✅ Dataset uploaded (id: dataset-abc123)

4. Creating evaluation with testing criteria...
   ✅ Evaluation created (id: eval_def456)

5. Running evaluation on collected responses...
   ✅ Evaluation run created (id: evalrun_ghi789)

6. Waiting for evaluation to complete...
   ⏳ Status: running

============================================================
  Copilot Studio Evaluation Results
============================================================

  ✅ Result Counts: ResultCounts(errored=0, failed=1, passed=9, total=10)

  📊 Output Items (10 total):
  --------------------------------------------------
  ...

  🔗 Report URL: https://ai.azure.com/.../eval/...
```

</details>

#### Task 3.3: Analyze results in the Foundry Portal

Click the **Report URL** in the output to view results in the Foundry portal:

1. **Summary** — overall pass/fail counts across all evaluators
2. **Per-row results** — drill into individual queries to see scores and reasons
3. **Evaluator breakdown** — which evaluators had the most failures

Compare the Copilot Studio agent's scores against the Foundry Agent Service agents from Challenge 5. Are there differences in coherence, fluency, or groundedness?

---

### Task 4: Iterate and Improve

Now that you have a baseline, try improving your Copilot Studio agent and re-evaluating:

#### Task 4.1: Update your Copilot Studio agent

In Copilot Studio, try one or more of these changes:
- **Add knowledge sources**: Upload equipment manuals, maintenance procedures, or sensor threshold documentation
- **Refine system instructions**: Make the agent's instructions more specific about the manufacturing domain
- **Add topics**: Create structured conversation topics for common query patterns

#### Task 4.2: Re-run evaluation

After making changes, publish your agent and re-run the evaluation:

```bash
python agents/evaluate_copilot_studio.py
```

Compare the new results against your baseline. Key questions:
- Did **groundedness** improve after adding knowledge sources?
- Did **coherence** improve after refining system instructions?
- Did **f1_score** improve against the ground truth answers?

> [!TIP]
> You can view all evaluation runs in the Foundry portal under **Evaluation** to compare runs side-by-side over time.

<br/>
🎉 Congratulations! You've evaluated a Copilot Studio agent using Azure AI Foundry cloud evaluation.

## 🚀 Go Further

> [!NOTE]
> Finished early? These tasks are **optional** extras for exploration. Feel free to move on — you can always come back later!

<details>
<summary>Add custom evaluators for Copilot Studio responses</summary>

Reuse the custom evaluators from Challenge 5 to evaluate Copilot Studio responses:

```python
from challenge_5.evaluators.factory_evaluators import (
    AlertAccuracyEvaluator,
    DiagnosisQualityEvaluator,
)

evaluator = AlertAccuracyEvaluator()
result = evaluator(
    response=copilot_response.response_text,
    ground_truth=expected_classification
)
```

Do the domain-specific evaluators reveal different quality aspects compared to the built-in evaluators?

</details>

<details>
<summary>Set up scheduled evaluation for Copilot Studio</summary>

Combine the Copilot Studio client with Challenge 6's scheduled evaluation pattern:

1. Collect fresh responses from Copilot Studio on a schedule
2. Upload to Foundry and trigger cloud evaluation
3. Set up alerts for quality regressions

This creates a continuous quality monitoring loop for your Copilot Studio agents.

</details>

<details>
<summary>Compare Foundry Agent Service vs. Copilot Studio</summary>

Run the same evaluation queries against both:
- A Foundry Agent Service agent (from Challenge 5)
- A Copilot Studio agent (this challenge)

Compare metrics:
- Which agent has better **groundedness** for the manufacturing domain?
- Which has better **task_adherence** for equipment-specific queries?
- How do **fluency** and **coherence** compare?

</details>

## 🛠️ Troubleshooting and FAQ

<details>
<summary>Problem: <code>AADSTS65001: The user or administrator has not consented</code></summary>

The `CopilotStudio.Copilots.Invoke` permission needs admin consent:

1. Go to Entra ID > App registrations > your app > API permissions
2. Click **Grant admin consent for [your org]**
3. Or ask your tenant admin to grant consent

</details>

<details>
<summary>Problem: <code>ModuleNotFoundError: No module named 'microsoft.agents'</code></summary>

The Microsoft Agents SDK is in preview. Install it explicitly:

```bash
uv add microsoft-agents-copilotstudio-client microsoft-agents-activity
```

</details>

<details>
<summary>Problem: Empty responses from Copilot Studio agent</summary>

Check that:
1. Your agent is **published** in Copilot Studio (draft agents aren't accessible via SDK)
2. The `COPILOTSTUDIOAGENT__SCHEMANAME` matches the agent's schema name (not display name)
3. The `COPILOTSTUDIOAGENT__ENVIRONMENTID` is the Power Platform environment ID (not the Dataverse org ID)

</details>

<details>
<summary>Problem: MSAL authentication window doesn't appear</summary>

The client uses interactive browser authentication. Ensure:
1. Your redirect URI in the App Registration is `http://localhost`
2. The platform is configured as **Mobile and desktop applications**
3. Your browser is not blocking pop-ups

If running in a headless environment, you'll need to switch to device code flow by modifying `copilot_studio_client.py` to use `acquire_token_by_device_flow()`.

</details>

## 🧠 Conclusion and Reflection

Let's recap what we did in this challenge.

In [Task 1](#task-1-configure-prerequisites), we set up the prerequisites for connecting to a Copilot Studio agent — the Entra ID App Registration, environment variables, and SDK dependencies.

In [Task 2](#task-2-collect-responses-from-copilot-studio), we reviewed the Copilot Studio client wrapper and evaluation dataset that drives the batch evaluation.

In [Task 3](#task-3-run-foundry-cloud-evaluation), we ran **Foundry cloud evaluation** on responses collected from a Copilot Studio agent — using the same built-in evaluators (coherence, fluency, groundedness, relevance, violence, f1_score) that work with Foundry Agent Service agents.

In [Task 4](#task-4-iterate-and-improve), we iterated on the Copilot Studio agent and compared evaluation results to measure improvement.

> [!NOTE]
> **Key takeaway**: Azure AI Foundry evaluation is not limited to agents built with the Foundry Agent Service. Any conversational AI — including Copilot Studio agents — can be evaluated using the same tooling. The pattern is:
>
> 1. Collect responses from your agent (any framework)
> 2. Upload as a dataset to Foundry
> 3. Run cloud evaluation with built-in evaluators
> 4. View results in the Foundry portal
>
> This makes Foundry the **single pane of glass** for evaluating all your AI agents, regardless of how they were built.

---

Further reading:

- [Microsoft Agents SDK - Copilot Studio Client](https://github.com/microsoft/Agents/tree/main/samples/python/copilotstudio-client)
- [Azure AI Projects SDK (v2) Evaluation Samples](https://github.com/Azure/azure-sdk-for-python/blob/main/sdk/ai/azure-ai-projects/samples/evaluations/README.md)
- [Evaluate your AI agents](https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/develop/agent-evaluate-sdk)
- [Cloud evaluations in Foundry](https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/develop/cloud-evaluation)

---

**Previous step:** [Challenge 6](../challenge-6/README.md) - Continuous Evaluation & Production Monitoring
