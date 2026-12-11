import asyncio
import threading
import time


def test_persistence_calls_do_not_block_event_loop():
    from app.adapters.async_persistence import AsyncRagRepository

    main_thread = threading.get_ident()

    class Store:
        def candidate_identifiers(self, user_id, source_ids, limit):
            assert threading.get_ident() != main_thread
            time.sleep(0.05)
            return []

    async def exercise():
        repository = AsyncRagRepository(Store())
        task = asyncio.create_task(repository.candidate_identifiers("u", (), 20))
        await asyncio.sleep(0.01)
        assert not task.done()
        assert await task == []

    asyncio.run(exercise())
