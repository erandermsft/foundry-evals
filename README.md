# Evaluating AI Agents in Azure AI Foundry

Welcome to the **Agent Evaluation** challenges — an extension of the [Intelligent Predictive Maintenance Hackathon](https://github.com/microsoft/agentic-factory-hack). In these challenges, you'll learn how to evaluate the AI agents you've built and establish continuous quality monitoring using **Azure AI Foundry**.

## Introduction

Building agents is only half the story. Before deploying to production, you need to verify that agents make the right tool calls, resolve user intent correctly, and produce safe, grounded responses. After deployment, you need continuous monitoring to catch regressions and drift.

These challenges teach you how to use the **Azure AI Evaluation SDK** and **Microsoft Foundry** to:
- Evaluate agent quality, safety, and task adherence
- Build custom evaluators for your manufacturing domain
- Run evaluations at scale in the cloud
- Set up continuous evaluation for production monitoring

## Prerequisites

These challenges build on the agents created in the [agentic-factory-hack](https://github.com/microsoft/agentic-factory-hack). You should have completed at least:

- **[Challenge 0](https://github.com/microsoft/agentic-factory-hack/blob/main/challenge-0/README.md)**: Environment Setup & Data Foundation
- **[Challenge 1](https://github.com/microsoft/agentic-factory-hack/blob/main/challenge-1/README.md)**: Anomaly Detection and Fault Diagnosis Agents
- **[Challenge 3](https://github.com/microsoft/agentic-factory-hack/blob/main/challenge-3/README.md)**: Maintenance Scheduler & Parts Ordering Agents

You will also need:
- An active **Azure subscription** with **Owner** rights
- **Python 3.9+**
- Access to **Azure AI Foundry** (new portal experience)
- Azure OpenAI deployment with a GPT model (e.g., `gpt-4.1`)

> [!IMPORTANT]  
> These challenges use the **new Foundry** portal and APIs, not the classic AI Hub. Make sure the new Foundry portal experience is enabled.

## Challenges

| Challenge | Title | Duration | Description |
|-----------|-------|----------|-------------|
| **[Challenge 5](./challenge-5/README.md)** | Agent Evaluation with Azure AI Foundry | 60 min | Evaluate your agents locally and in the cloud using built-in and custom evaluators |
| **[Challenge 6](./challenge-6/README.md)** | Continuous Evaluation & Production Monitoring | 45 min | Set up continuous evaluation, scheduled testing, and observability dashboards |
| **[Challenge 7](./challenge-7/README.md)** | Evaluate a Copilot Studio Agent | 45 min | Connect to a Copilot Studio agent and evaluate it using Foundry cloud evaluation |

## Architecture

These challenges add an evaluation layer on top of the agents you've already built:

```
┌─────────────────────────────────────────────────────────────────┐
│                    EVALUATION LAYER                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────────┐  │
│  │ Local Eval   │  │ Cloud Eval   │  │ Continuous Eval       │  │
│  │ (SDK)        │  │ (Foundry)    │  │ (Production)          │  │
│  └──────┬───────┘  └──────┬───────┘  └───────────┬───────────┘  │
│         │                 │                       │              │
│  ┌──────▼─────────────────▼───────────────────────▼──────────┐  │
│  │              Evaluators                                    │  │
│  │  Built-in: IntentResolution, ToolCallAccuracy,             │  │
│  │            TaskAdherence, Groundedness, Relevance          │  │
│  │  Safety:   Violence, ContentSafety, IndirectAttack         │  │
│  │  Custom:   RepairPlanCompleteness, AlertAccuracy           │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│                    AGENT LAYER (from agentic-factory-hack)       │
│                                                                  │
│  Anomaly ──▶ Fault ──▶ Repair ──▶ Scheduler ──▶ Parts           │
│  Classification  Diagnosis  Planner    Scheduler    Ordering     │
│                                                                  │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  Copilot Studio Agent (external, evaluated via SDK)       │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                  │
├─────────────────────────────────────────────────────────────────┤
│                    AZURE RESOURCES                               │
│  Foundry Project │ Azure OpenAI │ Cosmos DB │ App Insights       │
└─────────────────────────────────────────────────────────────────┘
```

## Getting Started

```bash
# Clone this repo alongside your agentic-factory-hack fork
git clone https://github.com/your-org/foundry-evals.git
cd foundry-evals

# Install dependencies for Challenge 5
cd challenge-5
uv sync

# Ensure your .env file from agentic-factory-hack is available
export $(cat /path/to/agentic-factory-hack/.env | xargs)
```

## Related Resources

- [Azure AI Projects SDK (v2) Evaluation Samples](https://github.com/Azure/azure-sdk-for-python/blob/main/sdk/ai/azure-ai-projects/samples/evaluations/README.md)
- [Evaluate your AI agents](https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/develop/agent-evaluate-sdk)
- [Cloud evaluations in Foundry](https://learn.microsoft.com/en-us/azure/ai-foundry/how-to/develop/cloud-evaluation)
- [Evaluation approach for generative AI](https://learn.microsoft.com/en-us/azure/ai-foundry/concepts/evaluation-approach-gen-ai)
- [Built-in evaluators reference](https://learn.microsoft.com/en-us/azure/ai-foundry/concepts/built-in-evaluators)
