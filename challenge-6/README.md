# Challenge 6: Continuous Evaluation & Production Monitoring

Welcome to Challenge 6!

In this challenge, you'll set up continuous evaluation and production monitoring for your factory maintenance agents. You'll establish quality baselines, configure automated evaluation pipelines, and set up observability dashboards to catch regressions before they impact operations.

**Expected duration**: 45 min

**Prerequisites**: 
- [Challenge 0](https://github.com/microsoft/agentic-factory-hack/blob/main/challenge-0/README.md) successfully completed
- [Challenge 5](../challenge-5/README.md) completed (evaluation understanding)

## 🎯 Objective

The goals for this challenge are:

- Establish **quality baselines** for your factory agents
- Set up **scheduled evaluations** that run automatically
- Configure **quality gates** for CI/CD pipelines
- Explore the **Foundry observability dashboard** for production monitoring

## 🧭 Context and Background

### The Evaluation Lifecycle

Evaluation isn't a one-time activity—it's a continuous practice across the AI application lifecycle:

```
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│  Development  │───▶│ Pre-Production│───▶│  Production   │
│               │    │               │    │               │
│ • Local eval  │    │ • Cloud eval  │    │ • Continuous  │
│ • Quick       │    │ • Full test   │    │   evaluation  │
│   iterations  │    │   dataset     │    │ • Monitoring  │
│ • Custom      │    │ • Quality     │    │ • Scheduled   │
│   evaluators  │    │   gates       │    │   testing     │
│               │    │ • CI/CD       │    │ • Alerts      │
└───────────────┘    └───────────────┘    └───────────────┘
    Challenge 5          Challenge 5          Challenge 6
    (Tasks 1-3)          (Tasks 4-5)          (This challenge)
```

### Why Continuous Monitoring?

Agents can degrade over time due to:
- **Model updates**: Azure OpenAI model versions change, affecting behavior
- **Data drift**: Factory conditions evolve, making training data stale
- **Tool changes**: Backend APIs change, breaking tool call patterns
- **Prompt rot**: System instructions become less effective as context shifts

Continuous evaluation catches these issues early—before they result in missed anomalies, incorrect diagnoses, or flawed maintenance plans.

### Monitoring Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                   PRODUCTION MONITORING                        │
├──────────────────────────────────────────────────────────────┤
│                                                                │
│  ┌─────────────────┐  ┌──────────────┐  ┌────────────────┐   │
│  │ Continuous Eval  │  │ Scheduled    │  │ Observability  │   │
│  │                  │  │ Eval         │  │ Dashboard      │   │
│  │ Samples 10% of  │  │              │  │                │   │
│  │ production       │  │ Runs daily/  │  │ Real-time      │   │
│  │ responses and    │  │ weekly with  │  │ metrics,       │   │
│  │ evaluates them   │  │ test dataset │  │ traces, and    │   │
│  │ automatically    │  │              │  │ quality scores │   │
│  └────────┬─────────┘  └──────┬───────┘  └───────┬────────┘  │
│           │                   │                    │           │
│  ┌────────▼───────────────────▼────────────────────▼────────┐ │
│  │                 Application Insights                      │ │
│  │  Metrics │ Traces │ Alerts │ Dashboards │ Logs            │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                │
├──────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────────┐ │
│  │              Quality Gates (CI/CD)                        │ │
│  │                                                           │ │
│  │  PR opened ──▶ Run eval ──▶ Check thresholds ──▶ Gate    │ │
│  │                                                           │ │
│  │  Minimum scores:                                          │ │
│  │    relevance ≥ 3.0                                        │ │
│  │    coherence ≥ 3.0                                        │ │
│  │    groundedness ≥ 3.0                                     │ │
│  │    task_adherence ≥ 3.0                                   │ │
│  └──────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

## ✅ Tasks

### Task 1: Establish Quality Baselines

Before monitoring for regressions, you need to know what "good" looks like. Run the setup script to create a baseline evaluation.

#### Task 1.1: Install dependencies

```bash
cd challenge-6
uv sync
```

#### Task 1.2: Run the baseline setup

```bash
python scripts/continuous_eval_setup.py
```

This script:
1. Creates a Foundry Agent
2. Sets up a **continuous evaluation rule** using `project_client.evaluation_rules.create_or_update()`
3. Generates agent responses to trigger automatic evaluation
4. Checks for evaluation results

<details>
<summary>You should see output similar to this:</summary>

```
============================================================
  Continuous Evaluation Setup (v2 SDK)
============================================================

1. Creating agent...
   ✅ Agent created (name: AnomalyClassificationAgent-ContinuousEval, version: 1)

2. Creating evaluation definition for continuous eval...
   ✅ Evaluation created (id: eval_abc123)

3. Creating continuous evaluation rule...
   ✅ Continuous eval rule created (id: factory-agent-continuous-eval)

4. Running agent queries to generate evaluation data...
   [1/5] Response: {"status": "medium", ...}
   [2/5] Response: {"status": "normal", ...}
   ...

5. Waiting for continuous evaluation runs...
   ✅ Found 3 evaluation run(s): evalrun_1, evalrun_2, evalrun_3

  🔗 View evaluation results: https://ai.azure.com/.../eval/...
```

</details>

#### Task 1.3: View baseline results in the portal

1. Navigate to [**ai.azure.com**](https://ai.azure.com)
2. Select your project
3. Go to **Evaluation**
4. Find the "Factory Agents - Baseline" run
5. Note the scores—these are your baselines

---

### Task 2: Scheduled Evaluations

Schedule recurring evaluations to automatically test your agents on a regular basis.

#### Task 2.1: Review the scheduled evaluation script

Examine [scripts/scheduled_eval.py](./scripts/scheduled_eval.py).

Key features:
- Uploads the evaluation dataset to Foundry
- Creates an evaluation definition with testing criteria
- Uses `project_client.beta.schedules.create_or_update()` to create a **daily schedule**
- The schedule runs evaluation against the test dataset every day at 9 AM

#### Task 2.2: Run the scheduled evaluation setup

```bash
python scripts/scheduled_eval.py
```

<details>
<summary>You should see output similar to this:</summary>

```
============================================================
  Scheduled Evaluation Setup (v2 SDK)
============================================================

1. Uploading evaluation dataset...
   ✅ Dataset uploaded (id: dataset-abc123)

2. Creating evaluation definition...
   ✅ Evaluation created (id: eval_def456)

3. Defining scheduled evaluation run...

4. Creating daily evaluation schedule...
   ✅ Schedule created (id: factory-agent-daily-eval)

5. Verifying schedule...
   Scheduled runs for factory-agent-daily-eval:
   ...

============================================================
  Scheduled Evaluation Summary
============================================================

  Schedule: factory-agent-daily-eval
  Frequency: Daily at 9:00 AM
  Evaluators: coherence, violence, f1_score
```

</details>

#### Task 2.3: Customize the schedule

Open `scripts/scheduled_eval.py` and try:
- Changing the schedule frequency (e.g., hourly instead of daily)
- Adding more evaluators to `testing_criteria`
- Using a different dataset with edge cases

---

### Task 3: Explore the Observability Dashboard

The Foundry portal provides built-in dashboards for monitoring agent performance in production.

#### Task 3.1: Navigate to the observability dashboard

1. Go to [**ai.azure.com**](https://ai.azure.com)
2. Select your project
3. Navigate to **Observability** in the left sidebar

#### Task 3.2: Explore available views

| Dashboard | What it shows |
|-----------|--------------|
| **Monitoring** | Real-time quality metrics, token usage, latency |
| **Tracing** | Distributed traces for agent runs, tool calls, model invocations |
| **Evaluation** | Historical evaluation results, trend charts, regression alerts |

#### Task 3.3: Set up continuous evaluation in the portal

1. In the **Observability > Monitoring** section
2. Click **Set up continuous evaluation**
3. Configure:
   - **Agent**: Select one of your deployed agents
   - **Evaluators**: IntentResolution, TaskAdherence, Relevance
   - **Sampling rate**: 10% (evaluates 1 in 10 production responses)
4. Save the configuration

> [!NOTE]
> Continuous evaluation incurs costs for each evaluated response. Start with a low sampling rate (5-10%) and increase as needed.

#### Task 3.4: Review traces

If you ran the agents in Challenge 3 with tracing enabled, traces should appear in the **Tracing** view:

1. Click on a trace to see the full execution timeline
2. Observe:
   - **Model calls**: Prompts, responses, token usage
   - **Tool calls**: Which tools were invoked and their results
   - **Latency breakdown**: Where time is spent in the agent workflow

---

### Task 4: CI/CD Integration

Integrate evaluation into your deployment pipeline so that every change to agent code or prompts is automatically tested.

#### Task 4.1: Review the CI/CD guide

The setup script printed CI/CD integration guides for both **GitHub Actions** and **Azure DevOps**. Key concepts:

1. **Trigger**: Run evaluations when agent code or prompts change
2. **Evaluate**: Submit cloud evaluation against the test dataset
3. **Gate**: Check results against minimum thresholds
4. **Block**: Fail the pipeline if quality drops

#### Task 4.2: Create a quality gate script

Create a simple script that checks evaluation results:

```python
import json
import sys

MIN_SCORES = {
    "relevance": 3.0,
    "coherence": 3.0,
    "groundedness": 3.0,
}

# Load results from cloud evaluation
with open("evaluation_results.json") as f:
    results = json.load(f)

metrics = results.get("metrics", {})
failures = []

for metric, min_score in MIN_SCORES.items():
    actual = metrics.get(metric, 0)
    if actual < min_score:
        failures.append(f"{metric}: {actual:.2f} < {min_score}")

if failures:
    print("❌ Quality gate FAILED:")
    for f in failures:
        print(f"   {f}")
    sys.exit(1)
else:
    print("✅ All quality gates passed")
```

> [!TIP]
> Store your quality thresholds in a configuration file (e.g., `quality_gates.json`) so they can be version-controlled and reviewed alongside agent changes.

<br/>
🎉 Congratulations! You've set up continuous evaluation and production monitoring for your factory agents.

## 🚀 Go Further

> [!NOTE]
> Finished early? These tasks are **optional** extras for exploration.

<details>
<summary>Set up Azure Monitor alerts</summary>

Create alert rules in Application Insights that trigger when agent quality drops:

1. Go to **Application Insights** in the Azure portal
2. Select **Alerts** > **Create alert rule**
3. Configure conditions:
   - Metric: Custom metric from evaluation (e.g., `relevance_score`)
   - Condition: Average < 3.0 over 1 hour
4. Set action group to send email/Teams notification

</details>

<details>
<summary>Run adversarial red teaming</summary>

Use the AI Red Teaming Agent to continuously test your agents for safety vulnerabilities:

```python
from azure.ai.evaluation.simulator import AdversarialSimulator, AdversarialScenario

simulator = AdversarialSimulator(
    azure_ai_project=project_endpoint,
    credential=DefaultAzureCredential()
)

# Run red team evaluation
outputs = await simulator(
    scenario=AdversarialScenario.ADVERSARIAL_QA,
    max_conversation_turns=3,
    max_simulation_results=20,
    target=your_agent_callback
)
```

Schedule this weekly to catch emerging attack patterns.

</details>

<details>
<summary>Create a custom monitoring dashboard</summary>

Build a Power BI or Grafana dashboard connected to Application Insights:

1. Export evaluation metrics to Application Insights custom metrics
2. Create dashboard panels for:
   - Quality scores over time (line chart)
   - Pass/fail rates per evaluator (bar chart)
   - Agent comparison (radar chart)
   - Cost per evaluation (area chart)

</details>

<details>
<summary>Implement A/B testing for agent prompts</summary>

When iterating on agent system prompts:

1. Create two versions of the agent with different prompts
2. Run the same evaluation dataset against both
3. Compare metrics side-by-side in the Foundry portal
4. Deploy the version with better scores

The Foundry portal's evaluation comparison view makes this easy—select multiple evaluation runs to see metrics side-by-side.

</details>

## 🛠️ Troubleshooting and FAQ

<details>
<summary>Problem: Continuous evaluation not showing data</summary>

- Verify the agent is receiving production traffic
- Check that the sampling rate is > 0%
- Ensure Application Insights is connected to the project
- Wait 15-30 minutes for initial data to appear

</details>

<details>
<summary>Problem: Quality gate script exits with error</summary>

- Check that the evaluation completed (not still running or failed)
- Verify the metrics dictionary contains the expected keys
- Ensure the evaluation dataset matches the expected schema

</details>

<details>
<summary>Problem: Traces not appearing in the dashboard</summary>

- Confirm `APPLICATIONINSIGHTS_CONNECTION_STRING` is set
- Verify tracing packages are installed: `azure-monitor-opentelemetry`
- Check that the agents have tracing enabled (see Challenge 3)

</details>

## 🧠 Conclusion and Reflection

In this challenge, you've established a complete evaluation lifecycle for your factory agents:

1. **Baselines** — You know what "good" looks like for your agents
2. **Quality Gates** — Automated checks prevent quality regressions
3. **Continuous Monitoring** — Production agent quality is tracked in real-time
4. **CI/CD Integration** — Every code change is evaluated before deployment

### Key Takeaways

- **Evaluation is continuous** — not a one-time task. Agent quality can drift over time.
- **Custom evaluators** fill the gap where built-in metrics don't capture domain-specific requirements.
- **Quality gates** are your safety net — they catch regressions before they reach production.
- **Observability** (traces + metrics + evaluations) gives you the full picture of agent health.

### Connecting It All Together

Across all challenges, you've built a complete agentic system:

| Challenge | What you built | Evaluation aspect |
|-----------|---------------|-------------------|
| Challenge 0-1 | Anomaly Classification & Fault Diagnosis agents | Agents to evaluate |
| Challenge 2 | Repair Planner agent | Agent with complex tool interactions |
| Challenge 3 | Scheduler & Parts Ordering with tracing | Observability foundation |
| Challenge 4 | Multi-agent workflow | End-to-end system to monitor |
| **Challenge 5** | **Local & cloud evaluation** | **Quality measurement** |
| **Challenge 6** | **Continuous monitoring & CI/CD** | **Production safety net** |

The agents handle factory operations. The evaluations ensure they do it correctly. Together, they form a production-ready AI system that maintains quality over time.

---

Further reading:

- [Continuous evaluation for agents](https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/continuous-evaluation-agents)
- [Monitor agents dashboard](https://learn.microsoft.com/en-us/azure/ai-foundry/observability/how-to/how-to-monitor-agents-dashboard)
- [Trace your application](https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/develop/trace-application)
- [Evaluation approach for generative AI](https://learn.microsoft.com/en-us/azure/ai-foundry/concepts/evaluation-approach-gen-ai)

---

**Previous step:** [Challenge 5](../challenge-5/README.md) - Agent Evaluation with Azure AI Foundry  
**Next step:** [Challenge 7](../challenge-7/README.md) - Evaluate a Copilot Studio Agent
