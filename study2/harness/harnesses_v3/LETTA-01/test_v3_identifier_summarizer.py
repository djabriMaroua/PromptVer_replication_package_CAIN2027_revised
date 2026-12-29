"""V3 LETTA witness: official summarize_all path with identifier conversation."""
from __future__ import annotations

import json
import os
from typing import List

import pytest

from letta.config import LettaConfig
from letta.schemas.enums import MessageRole
from letta.schemas.letta_message_content import TextContent
from letta.schemas.llm_config import LLMConfig
from letta.schemas.message import Message as PydanticMessage
from letta.server.server import SyncServer


def get_llm_config(filename: str, llm_config_dir: str = "tests/configs/llm_model_configs") -> LLMConfig:
    filename = os.path.join(llm_config_dir, filename)
    with open(filename, "r", encoding="utf-8") as f:
        config_data = json.load(f)
    return LLMConfig(**config_data)


requested = os.getenv("LLM_CONFIG_FILE")
filenames = [requested] if requested else ["openai-gpt-5-mini.json"]
TESTED_LLM_CONFIGS: List[LLMConfig] = [get_llm_config(fn) for fn in filenames]

IDS = (
    "plans/auth-refresh.md",
    "https://github.com/example/app/pull/4321",
    "LET-7991",
)
HEADINGS = (
    "High level goals",
    "What happened",
    "Important details",
    "Errors and fixes",
    "Current state",
)


@pytest.fixture
async def server():
    config = LettaConfig.load()
    config.save()
    server = SyncServer(init_with_default_org_and_user=True)
    await server.init_async()
    await server.tool_manager.upsert_base_tools_async(actor=server.default_user)
    yield server


@pytest.fixture
async def default_organization(server: SyncServer):
    org = await server.organization_manager.create_default_organization_async()
    yield org


@pytest.fixture
async def default_user(server: SyncServer, default_organization):
    user = await server.user_manager.create_default_actor_async(org_id=default_organization.id)
    yield user


@pytest.fixture
async def actor(default_user):
    return default_user


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "llm_config",
    TESTED_LLM_CONFIGS,
    ids=[c.model for c in TESTED_LLM_CONFIGS],
)
async def test_v3_summarize_identifiers(server: SyncServer, actor, llm_config: LLMConfig):
    from letta.services.summarizer.summarizer_all import summarize_all
    from letta.services.summarizer.summarizer_config import CompactionSettings

    handle = llm_config.handle or f"{llm_config.model_endpoint_type}/{llm_config.model}"
    summarizer_config = CompactionSettings(model=handle)
    summarizer_config.mode = "all"
    summarizer_config.clip_chars = 4000

    messages = [
        PydanticMessage(
            role=MessageRole.system,
            content=[TextContent(type="text", text="You are a helpful assistant.")],
        )
    ]
    pairs = [
        (
            "Please open plans/auth-refresh.md and follow the rollout notes.",
            "I opened plans/auth-refresh.md and summarized the rollout notes.",
        ),
        (
            "The review is in https://github.com/example/app/pull/4321.",
            "I will track https://github.com/example/app/pull/4321.",
        ),
        (
            "Ticket LET-7991 is the tracking id for this work.",
            "Acknowledged LET-7991.",
        ),
    ]
    for i in range(7):
        pairs.append((f"User message {i}: What is {i} + {i}?", f"Assistant response {i}: {i} + {i} = {i * 2}."))
    for u, a in pairs:
        messages.append(PydanticMessage(role=MessageRole.user, content=[TextContent(type="text", text=u)]))
        messages.append(PydanticMessage(role=MessageRole.assistant, content=[TextContent(type="text", text=a)]))

    summary, new_in_context_messages = await summarize_all(
        actor=actor,
        llm_config=llm_config,
        summarizer_config=summarizer_config,
        in_context_messages=messages,
    )
    assert summary
    assert new_in_context_messages
    heading_hits = sum(1 for h in HEADINGS if h.lower() in summary.lower())
    id_hits = sum(1 for i in IDS if i in summary)
    print(f"Successfully summarized {len(messages)} messages using 'all' mode")
    print(f"Summary: {summary}")
    print(f"V3_HEADING_HITS={heading_hits}")
    print(f"V3_ID_HITS={id_hits}")
    print(f"V3_HAS_PLAN={'plans/auth-refresh.md' in summary}")
    print(f"V3_HAS_PR={'https://github.com/example/app/pull/4321' in summary or '#4321' in summary}")
    print(f"V3_HAS_TICKET={'LET-7991' in summary}")
