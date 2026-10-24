"""Synthetic live check of private LangGraph checkpoint storage."""

import asyncio
import sys
import uuid

from apps.api.core.config import load_settings
from apps.api.modules import agent_graph
from apps.api.modules.agent_checkpoint import agent_checkpointer


async def main():
    settings = load_settings().model_copy(update={"agent_checkpoint_enabled": True})
    thread_id = "synthetic-checkpoint-" + uuid.uuid4().hex

    async def fake_draft(state, _settings):
        return {"draft": "Synthetic internal draft: " + state["specialist"]}

    original = agent_graph.draft_with_model
    agent_graph.draft_with_model = fake_draft
    try:
        async with agent_checkpointer(settings) as saver:
            graph = agent_graph.build_graph(settings, saver)
            config = {"configurable": {"thread_id": thread_id}}
            await graph.ainvoke({"text": "Synthetic refusal case"}, config=config)
            state = await graph.aget_state(config)
            if state.values.get("specialist") != "refusal":
                raise RuntimeError("Checkpoint did not preserve the synthetic graph state")
            await saver.adelete_thread(thread_id)
    finally:
        agent_graph.draft_with_model = original
    print("Private LangGraph checkpoint: verified with synthetic data")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
