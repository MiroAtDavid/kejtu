"""Finite provider capabilities; shared by profiles, routing and generated UI contracts.

No IO or secrets live here. Saved profiles remain the only budget/settings owner.
New suppliers register here and implement a transport dialect when needed.
"""
from dataclasses import dataclass
import re
from types import MappingProxyType
from urllib.parse import urlsplit


@dataclass(frozen=True)
class ThinkingPolicy:
    dialect: str
    options: tuple[bool | str, ...]
    default: bool | str

    def accepts(self, value):
        return any(type(value) is type(option) and value == option for option in self.options)


LOCAL = ThinkingPolicy('ollama', (False, True, 'low', 'medium', 'high'), False)
DEEPSEEK = ThinkingPolicy('deepseek', (False, True, 'low', 'medium', 'high', 'max'), 'medium')
EFFORT = ThinkingPolicy('effort', ('low', 'high', 'max'), 'high')
GREENPT_GLM = ThinkingPolicy('effort', (False, 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'), 'medium')
ALWAYS = ThinkingPolicy('always', (True,), True)
PRESERVED = ThinkingPolicy('preserved', (True, False), True)
OPENROUTER = ThinkingPolicy('openrouter', (True, False, 'minimal', 'low', 'medium', 'high', 'xhigh'), True)


def openrouter_slug(model):
    # Keep one named model for the entire conversation, including tool results.
    # OpenRouter's automatic routers can select a different model every turn.
    return (isinstance(model, str) and len(model) <= 256
            and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._+-]*(?::[A-Za-z0-9._-]+)?', model) is not None
            and not model.startswith('openrouter/'))


KIMI_K3 = ('kimi-k3.1-pro', 'kimi-k3.1-pro-highspeed', 'kimi-k3')
KIMI_K2 = (('kimi-k2.7-code', ALWAYS), ('kimi-k2.7-code-highspeed', ALWAYS), ('kimi-k2.6', PRESERVED))
OPENAI = ThinkingPolicy('responses', ('low', 'medium', 'high', 'xhigh', 'max'), 'medium')
ANTHROPIC = ThinkingPolicy('anthropic', ('low', 'medium', 'high', 'xhigh', 'max'), 'medium')
OPENAI_LUNA = ThinkingPolicy('responses', (False, 'low', 'medium', 'high', 'xhigh', 'max'), 'medium')
RESPONSES_MODELS = (
    ('gpt-6.3-astra', OPENAI), ('gpt-6.2-sol', OPENAI), ('gpt-6.2-astra', OPENAI),
    ('gpt-6.1-sol', OPENAI), ('gpt-6.1-terra', OPENAI),
    ('gpt-6-astra', OPENAI), ('gpt-6-luna', OPENAI_LUNA),
)


@dataclass(frozen=True)
class ResponsesCompaction:
    """Explicit connection and model opt-in. Sharing an adapter is insufficient."""
    models: frozenset[str]
    state_bytes: int


OPENAI_COMPACTING_MODELS = frozenset(('gpt-6.3-astra', 'gpt-6.2-astra', 'gpt-6.2-sol'))
# The Responses input schema's encrypted_content maxLength for ASCII
# ciphertext. A local aggregate ceiling, not a promise of service acceptance.
OPENAI_CHECKPOINT_BYTES = 100 * 1024 * 1024


@dataclass(frozen=True)
class Provider:
    id: str
    label: str
    endpoint: str
    transport: str
    default_model: str
    default_context: int
    default_generation: int
    thinking: ThinkingPolicy
    models: tuple[tuple[str, ThinkingPolicy], ...] = ()
    preserve_reasoning: bool = False
    rejects_context_overflow: bool = False
    reasoning_state_format: str = 'completed_reasoning_v1'
    subscription: bool = False
    compaction: ResponsesCompaction | None = None
    uses_cache_scope: bool = False

    def compaction_for(self, model):
        if self.transport == 'responses' and self.compaction and model in self.compaction.models:
            return self.compaction
        return None

    @property
    def requires_key(self):
        return self.transport != 'ollama' and not self.subscription

    @property
    def unique_tool_ids(self):
        return self.transport in ('chat_completions', 'responses', 'anthropic')

    def thinking_for(self, model):
        if self.id == 'openrouter' and not openrouter_slug(model):
            raise ValueError('Choose a named OpenRouter model using its publisher/model slug.')
        if not self.models:
            return self.thinking
        for name, policy in self.models:
            if model == name:
                return policy
        raise ValueError(f'Choose a supported {self.label} model; its thinking contract must be known.')

    def validate(self, profile):
        if self.transport != 'ollama':
            # Credentials are scoped to this official origin; changing a model
            # address must never send another supplier's key to a new host.
            if profile.endpoint not in (self.endpoint, self.endpoint + '/'):
                raise ValueError(f'{self.label} requires its official HTTPS endpoint')
            if profile.keep_loaded:
                raise ValueError(f'{self.label} does not support local model residency')
        else:
            if not isinstance(profile.endpoint, str):
                raise ValueError('Local address must be an explicit loopback HTTP URL')
            url = urlsplit(profile.endpoint)
            if (url.scheme != 'http' or url.hostname not in {'127.0.0.1', '::1'}
                    or url.username is not None or url.password is not None or url.query or url.fragment
                    or url.path not in {'', '/'} or url.port is None):
                raise ValueError('Ollama requires a loopback HTTP endpoint with an explicit port')
        if not self.thinking_for(profile.model).accepts(profile.thinking_level):
            raise ValueError(f'Unsupported thinking setting for {self.label} / {profile.model}')

    def settings_descriptor(self):
        def options(policy):
            return ['on' if v is True else 'off' if v is False else v for v in policy.options]
        def model_option(name, policy):
            option = dict(model=name, thinking_options=options(policy))
            if self.id == 'kimi':
                # Advertised capacity is informational. Only the saved profile
                # decides how much history to send, including on old K2 chats.
                option.update(context_window=1048576 if name in KIMI_K3 else 262144,
                              legacy=name not in KIMI_K3)
            return option
        return dict(id=self.id, label=self.label, credential_required=self.requires_key,
                    editable_endpoint=self.transport == 'ollama', keep_loaded=self.transport == 'ollama',
                    thinking_options=options(self.thinking),
                    models=[model_option(name, policy) for name, policy in self.models])


PROVIDERS = MappingProxyType({p.id: p for p in (
    Provider('ollama', 'Local', 'http://127.0.0.1:11434', 'ollama',
             'qwen3.5:4b-q4_K_M', 32768, 8192, LOCAL),
    Provider('deepseek', 'DeepSeek', 'https://api.deepseek.com', 'chat_completions',
             'deepseek-flash', 264000, 16384, DEEPSEEK,
             preserve_reasoning=True, rejects_context_overflow=True,
             reasoning_state_format='deepseek_completed_reasoning_v1'),
    Provider('kimi', 'Kimi', 'https://api.moonshot.ai/v1', 'chat_completions',
             'kimi-k3.1-pro', 65536, 16384, EFFORT,
             models=tuple((name, EFFORT) for name in KIMI_K3) + KIMI_K2,
             preserve_reasoning=True, rejects_context_overflow=True, uses_cache_scope=True),
    Provider('greenpt', 'GreenPT EU', 'https://api.eu.greenpt.ai/v1', 'chat_completions',
             'glm-5.3-flash', 65536, 16384, GREENPT_GLM,
             models=(('glm-5.3-flash', GREENPT_GLM), ('glm-5.3', GREENPT_GLM)),
             preserve_reasoning=True, rejects_context_overflow=True),
    Provider('openrouter', 'OpenRouter', 'https://openrouter.ai/api/v1', 'chat_completions',
             'nvidia/nemotron-3.5-lightning:free', 65536, 8192, OPENROUTER,
             preserve_reasoning=True, rejects_context_overflow=True,
             reasoning_state_format='openrouter_chat_v1', uses_cache_scope=True),
    Provider('openai', 'OpenAI', 'https://api.openai.com/v1', 'responses',
             'gpt-6.1-sol', 65536, 16384, OPENAI,
             models=RESPONSES_MODELS,
             preserve_reasoning=True, rejects_context_overflow=True,
             reasoning_state_format='openai_responses_v1',
             compaction=ResponsesCompaction(OPENAI_COMPACTING_MODELS, OPENAI_CHECKPOINT_BYTES)),
    Provider('anthropic', 'Anthropic', 'https://api.anthropic.com/v1', 'anthropic',
             'claude-opus-5-5', 65536, 16384, ANTHROPIC,
             models=tuple((name, ANTHROPIC) for name in (
                 'claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5', 'claude-fable-5-2')),
             preserve_reasoning=True, rejects_context_overflow=True,
             reasoning_state_format='anthropic_messages_v1'),
    Provider('chatgpt', 'ChatGPT plan', 'https://api.openai.com/v1', 'responses',
             'gpt-6.1-sol', 240000, 16384, OPENAI,
             models=RESPONSES_MODELS,
             preserve_reasoning=True, rejects_context_overflow=True,
             reasoning_state_format='chatgpt_responses_v1', subscription=True, uses_cache_scope=True,
             compaction=ResponsesCompaction(OPENAI_COMPACTING_MODELS, OPENAI_CHECKPOINT_BYTES)),
)})


def provider(identifier: str) -> Provider:
    try:
        return PROVIDERS[identifier]
    except (KeyError, TypeError):
        raise ValueError('Unsupported model provider') from None
