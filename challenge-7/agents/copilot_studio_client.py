"""
Copilot Studio client wrapper for batch evaluation.

Connects to a Copilot Studio agent using the Microsoft Agents SDK,
sends queries, and collects responses for Foundry cloud evaluation.

Based on: https://github.com/microsoft/Agents/tree/main/samples/python/copilotstudio-client

Prerequisites:
- A published agent in Copilot Studio
- An Entra ID App Registration with CopilotStudio.Copilots.Invoke permission
- Environment variables configured (see .env.example)
"""

import asyncio
import logging
import os
from dataclasses import dataclass

from dotenv import load_dotenv
from msal import PublicClientApplication
from microsoft_agents.activity import ActivityTypes
from microsoft_agents.copilotstudio.client import (
    ConnectionSettings,
    CopilotClient,
)

load_dotenv()

logger = logging.getLogger(__name__)


@dataclass
class CopilotStudioResponse:
    """Captured response from a Copilot Studio agent."""

    query: str
    response_text: str
    suggested_actions: list[str]
    conversation_id: str


def _acquire_token(settings: ConnectionSettings) -> str:
    """Acquire a user token for Copilot Studio via MSAL interactive flow."""
    # This is YOUR app registration (with CopilotStudio.Copilots.Invoke permission),
    # NOT the Agent app ID from Copilot Studio Advanced settings.
    app_client_id = os.environ["EVAL_CLIENT_APP_ID"]
    tenant_id = os.environ["COPILOTSTUDIOAGENT__TENANTID"]

    pca = PublicClientApplication(
        client_id=app_client_id,
        authority=f"https://login.microsoftonline.com/{tenant_id}",
    )

    scopes = ["https://api.powerplatform.com/.default"]
    accounts = pca.get_accounts()

    if accounts:
        result = pca.acquire_token_silent(scopes, account=accounts[0])
        if result and "access_token" in result:
            return result["access_token"]

    logger.info("No cached token found — launching interactive login...")
    result = pca.acquire_token_interactive(scopes=scopes)
    if "access_token" not in result:
        raise RuntimeError(f"Token acquisition failed: {result.get('error_description', 'Unknown error')}")
    return result["access_token"]


def create_copilot_client() -> CopilotClient:
    """Create and return a CopilotClient connected to the configured agent."""
    settings = ConnectionSettings(
        environment_id=os.environ["COPILOTSTUDIOAGENT__ENVIRONMENTID"],
        agent_identifier=os.environ["COPILOTSTUDIOAGENT__SCHEMANAME"],
    )
    token = _acquire_token(settings)
    return CopilotClient(settings, token)


async def _ask_and_collect(
    client: CopilotClient,
    query: str,
    conversation_id: str,
) -> CopilotStudioResponse:
    """Send a single query and collect the full response."""
    texts: list[str] = []
    actions: list[str] = []

    async for reply in client.ask_question(query, conversation_id):
        if reply.type == ActivityTypes.message:
            if reply.text:
                texts.append(reply.text)
            if reply.suggested_actions:
                for action in reply.suggested_actions.actions:
                    actions.append(action.title)

    return CopilotStudioResponse(
        query=query,
        response_text="\n".join(texts),
        suggested_actions=actions,
        conversation_id=conversation_id,
    )


async def run_queries(
    queries: list[str],
    *,
    new_conversation_per_query: bool = True,
) -> list[CopilotStudioResponse]:
    """
    Run a batch of queries against the Copilot Studio agent.

    Args:
        queries: List of user queries to send.
        new_conversation_per_query: If True, start a fresh conversation for each
            query (recommended for independent evaluation). If False, reuse a
            single conversation (tests multi-turn context).

    Returns:
        List of CopilotStudioResponse objects.
    """
    client = create_copilot_client()
    responses: list[CopilotStudioResponse] = []

    conversation_id: str | None = None

    for i, query in enumerate(queries, 1):
        if new_conversation_per_query or conversation_id is None:
            # Start a new conversation
            async for action in client.start_conversation(True):
                if hasattr(action, "conversation") and action.conversation:
                    conversation_id = action.conversation.id

        if conversation_id is None:
            raise RuntimeError("Failed to start conversation with Copilot Studio agent")

        logger.info(f"[{i}/{len(queries)}] Sending: {query[:80]}...")
        result = await _ask_and_collect(client, query, conversation_id)
        responses.append(result)
        logger.info(f"[{i}/{len(queries)}] Response: {result.response_text[:120]}...")

    return responses


def run_queries_sync(
    queries: list[str],
    *,
    new_conversation_per_query: bool = True,
) -> list[CopilotStudioResponse]:
    """Synchronous wrapper around run_queries for non-async callers."""
    return asyncio.run(run_queries(queries, new_conversation_per_query=new_conversation_per_query))
