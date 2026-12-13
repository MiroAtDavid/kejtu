"""ChatGPT plan inference uses Kejtu's existing Responses/operation owners."""
import asyncio
import json
import uuid

from .openai import OpenAIResponses


class ChatGPTModel:
    supports_streaming = True

    def __init__(self, accounts):
        self.accounts = accounts
        self._namespace = uuid.uuid4()

    def _session_id(self, scope):
        if not scope:
            return None
        # A fresh adapter handles each call. Keep routing stable across tool
        # results and token refreshes without exposing local or account IDs.
        account = self.accounts.require()
        return uuid.uuid5(self._namespace, json.dumps([account['client_id'], account['subject'], scope]))

    async def stream(self, request, progress):
        # Refresh shares the admitted request deadline. No stale credential or
        # different billing path is tried when authentication is unavailable.
        async with asyncio.timeout_at(request.deadline):
            token = await self.accounts.access_token()
            session_id = self._session_id(request.cache_scope)
            return await OpenAIResponses('chatgpt', token, session_id=session_id).stream(request, progress)

    async def complete(self, request):
        return await self.stream(request, lambda event: None)
