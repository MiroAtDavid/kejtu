"""User-facing model errors. Only known reasons and numeric observations cross the pipe."""
import errno
from http.client import IncompleteRead, RemoteDisconnected
import json
import re
import socket
import ssl
from urllib.error import URLError

from ...core.records import Failure, OutputLimitExceeded
from ...core.checkpoints import SizeFailure


_DETAILS = {
    'provider_limit': 'The model exceeded the saved output limit for this call. Check Settings → Models → Advanced.',
    'provider_usage_missing': '{provider} finished without reporting an output token count. Kejtu could not check the per-call limit and stopped before running any tools from this response.',
    'chatgpt_usage_limit': 'The ChatGPT usage limit for this plan or app was reached. In Settings → Models, choose Manage beside ChatGPT plan, then Usage.',
    'chatgpt_ineligible': 'This ChatGPT account or workspace is ineligible for plan access.',
    'chatgpt_usage_unavailable': 'ChatGPT could not check plan usage. Try again later.',
    'chatgpt_account_unavailable': 'ChatGPT could not retrieve the account information. Try again later.',
    'chatgpt_capability': 'ChatGPT rejected a capability requested by Kejtu.',
    'chatgpt_route': 'ChatGPT plan access is unavailable for this request route.',
    'chatgpt_account_invalid': 'ChatGPT could not validate this account. Check the connection in Settings → Models.',
    'chatgpt_permission': 'ChatGPT denied this connection permission to make the request. Check the account and workspace in Settings → Models.',
    'chatgpt_authorization': 'ChatGPT rejected the saved authorization. Reconnect in Settings → Models.',
    'chatgpt_request': 'ChatGPT rejected this request without giving Kejtu a more specific reason.',
    'provider_context_limit': '{provider} reports that this request exceeds the model’s context window. Shorten the input or choose a larger supported window.',
    'openrouter_picture': 'OpenRouter sent an image in a chat reply. Kejtu could not save it. Choose a chat model and set the image model under Settings → Models → Image generation. Check provider activity before trying again.',
    'openrouter_route': 'OpenRouter found no matching endpoint. Check the model slug, tool support, thinking level and your OpenRouter privacy settings.',
    'provider_auth': '{provider} rejected the credentials. Check the connection in Settings → Models.',
    'provider_balance': '{provider} reports insufficient credit or billing quota. Check the provider account.',
    'provider_rate_limit': '{provider} is limiting requests. Wait before continuing.',
    'provider_service_error': '{provider} reported a service error. Try again later.',
    'provider_service_timeout': '{provider} timed out handling this request. Try again later.',
    'provider_connection': 'The connection to {provider} failed before Kejtu received a complete response. Check connectivity before continuing.',
    'provider_network_timeout': 'Kejtu timed out waiting for {provider} to respond.',
    'provider_interrupted': '{provider} stopped before delivering a complete response.',
    'checkpoint_interrupted': 'The connection to {provider} ended during compaction. No retry was sent. Check the last operation receipts before resuming.',
    'provider_worker_exit': 'The local model worker stopped without reporting a recognized cause. The request’s outcome is unknown.',
    'provider_unavailable': 'Kejtu could not complete the request to {provider}. No more specific cause was reported.',
    'provider_http': '{provider} rejected the request. No retry was sent.',
    'provider_configuration': 'This model worker could not use the saved provider configuration. Check Settings → Models.',
    'provider_filtered': '{provider} declined to return a complete answer under its content rules.',
    'invalid_response': '{provider} returned an incomplete or invalid response. Kejtu could not use it.',
    'response_size': 'The response from {provider} exceeded the size Kejtu can accept in one request.',
    'credential_required': 'This model connection needs credentials. Check Settings → Models.',
    'credential_exposure': 'The model response contained a credential. Kejtu discarded it.',
    'unsupported_tool': 'The model requested a tool that was unavailable for this call.',
    'invalid_tool_call': 'The model returned an invalid tool call. Kejtu could not execute it.',
    'provider_state_integrity': 'Conversation state is inconsistent. This model request was not sent.',
    'image_input_unavailable': 'Image input is invalid or unavailable for this model. Use a PNG or JPEG with Kimi K3, DeepSeek Flash or a supported Claude or OpenAI model.',
    'image_input_size': 'This request contains too many images. Continue with fewer document pages.',
    'request_size': 'The provider request is too large. Continue with fewer document pages or smaller images.',
}

_CHATGPT_CODES = {
    'subscription_sharing_usage_limit_exceeded': 'chatgpt_usage_limit',
    'subscription_sharing_user_not_eligible': 'chatgpt_ineligible',
    'subscription_sharing_usage_unavailable': 'chatgpt_usage_unavailable',
    'subscription_sharing_user_unavailable': 'chatgpt_account_unavailable',
    'subscription_sharing_unsupported_capability': 'chatgpt_capability',
    'subscription_sharing_route_not_supported': 'chatgpt_route',
    'subscription_sharing_invalid_user': 'chatgpt_account_invalid',
    'chatpass_v2_scope_not_authorized': 'chatgpt_permission',
    'chatpass_v2_invalid_authorization_context': 'chatgpt_authorization',
    'context_length_exceeded': 'provider_context_limit',
    'rate_limit_exceeded': 'provider_rate_limit',
    'server_error': 'provider_service_error',
    'content_filter': 'provider_filtered',
}


_API_CODES = frozenset(_CHATGPT_CODES) | {
    'invalid_api_key', 'invalid_request_error', 'insufficient_quota', 'billing_hard_limit_reached',
    'model_not_found', 'model_overloaded', 'invalid_prompt', 'invalid_value', 'unsupported_parameter',
    'content_policy_violation', 'tokens', 'requests',
}


# Only these labels can cross the worker pipe. Exception text can contain
# private hosts, credentials or provider data.
_CONNECTION_DETAILS = {
    'dns_temporary': 'DNS lookup temporarily failed.',
    'dns_lookup': 'DNS could not resolve the host.',
    'reset': 'The network connection was reset.',
    'remote_closed': 'The remote side closed the connection before sending a response.',
    'aborted': 'The network connection was aborted.',
    'refused': 'The host refused the connection.',
    'unreachable': 'The network or host was unreachable.',
    'broken_pipe': 'The connection closed during transmission.',
    'stream_eof': 'The stream ended before its completion event.',
    'timeout': 'The network wait timed out.',
    'certificate': 'TLS certificate verification failed.',
    'tls': 'TLS negotiation failed.',
    'permission': 'The operating system denied network access.',
    'other': 'The transport reported no more specific network cause.',
}


def _connection_code(cause):
    if cause == 'timeout':
        return 'provider_network_timeout'
    if cause == 'stream_eof':
        return 'provider_interrupted'
    return 'provider_connection'


def connection_failure(provider, error, *, request_id=None):
    error = error.reason if isinstance(error, URLError) else error
    if isinstance(error, (IncompleteRead, ssl.SSLEOFError)):
        cause = 'stream_eof'
    elif isinstance(error, RemoteDisconnected):
        cause = 'remote_closed'
    elif isinstance(error, ssl.SSLCertVerificationError):
        cause = 'certificate'
    elif isinstance(error, ssl.SSLError):
        cause = 'tls'
    elif isinstance(error, socket.gaierror):
        cause = 'dns_temporary' if error.errno == socket.EAI_AGAIN else 'dns_lookup'
    elif isinstance(error, TimeoutError):
        cause = 'timeout'
    elif isinstance(error, ConnectionResetError):
        cause = 'reset'
    else:
        cause = {errno.ECONNABORTED: 'aborted', errno.ECONNREFUSED: 'refused',
                 errno.EPIPE: 'broken_pipe', errno.ENETDOWN: 'unreachable',
                 errno.ENETUNREACH: 'unreachable', errno.EHOSTUNREACH: 'unreachable',
                 errno.EACCES: 'permission', errno.EPERM: 'permission'}.get(getattr(error, 'errno', None), 'other')
    return RequestFailure(_connection_code(cause), provider, connection_cause=cause, request_id=request_id)


class RequestFailure(Failure):
    def __init__(self, code, provider, status=None, *, provider_code=None, request_id=None, connection_cause=None,
                 subscription_event=None, subscription_code=None):
        self.status = status
        # Keep these private. Neither an unrecognized provider string nor a
        # subscription error body may cross the worker boundary.
        self.subscription_event = subscription_event if subscription_event in ('http', 'error', 'response.failed') else None
        self.subscription_code = None
        if self.subscription_event:
            self.subscription_code = (subscription_code if isinstance(subscription_code, str)
                                      and subscription_code in _API_CODES else
                                      'absent' if subscription_code in (None, 'absent') else 'unknown')
        self.provider_code = provider_code if isinstance(provider_code, str) and provider_code in _API_CODES else None
        self.request_id = request_id if isinstance(request_id, str) and re.fullmatch(r'req_[0-9a-fA-F-]{8,64}', request_id) else None
        detail = _DETAILS[code].format(provider=provider)
        if (isinstance(connection_cause, str) and connection_cause in _CONNECTION_DETAILS and
                code == _connection_code(connection_cause) and status is None and provider_code is None):
            self.connection_cause = connection_cause
            self.retryable_connection = connection_cause not in ('certificate', 'tls', 'permission', 'dns_lookup')
            detail += ' ' + _CONNECTION_DETAILS[connection_cause]
        if status is not None:
            detail += f' (HTTP {status})'
        if self.provider_code:
            detail += f' Provider code: {self.provider_code}.'
        if self.request_id:
            detail += f' Request ID: {self.request_id}.'
        super().__init__(code, detail)


def subscription_failure(code, status=None, *, event=None):
    reason = _CHATGPT_CODES.get(code) if isinstance(code, str) else None
    if reason is None:
        reason = {401: 'chatgpt_authorization', 403: 'chatgpt_permission',
                  408: 'provider_service_timeout', 429: 'provider_rate_limit',
                  504: 'provider_service_timeout'}.get(status)
    if reason is None:
        reason = 'provider_service_error' if status is not None and 500 <= status < 600 else 'chatgpt_request'
    return RequestFailure(reason, 'ChatGPT', status, subscription_event=event, subscription_code=code)


def failure_record(error):
    if isinstance(error, SizeFailure):
        return dict(code=error.code, stage=error.stage, size=error.size, limit=error.limit)
    if isinstance(error, OutputLimitExceeded):
        return {'code': error.code, 'output_tokens': error.output_tokens}
    if isinstance(error, RequestFailure):
        extra = {key: getattr(error, key) for key in ('status', 'provider_code', 'request_id', 'connection_cause',
                                                     'subscription_event', 'subscription_code')
                 if getattr(error, key) is not None}
        if extra:
            return dict(code=error.code, **extra)
    return error.code


def read_failure(body, provider, limit):
    try:
        reported = json.loads(body).get('_failure')
    except (ValueError, AttributeError, RecursionError):
        reported = None
    if isinstance(reported, str) and reported in _DETAILS:
        return RequestFailure(reported, provider)
    if isinstance(reported, dict):
        code = reported.get('code')
        if code in ('request_size', 'response_size') and set(reported) == {'code', 'stage', 'size', 'limit'}:
            try:
                failure = SizeFailure(reported['stage'], reported['size'], reported['limit'])
                if failure.code == code:
                    return failure
            except (ValueError, TypeError):
                pass
            return RequestFailure('invalid_response', provider)
        if code == 'provider_limit' and set(reported) == {'code', 'output_tokens'}:
            count = reported['output_tokens']
            if type(count) is int and limit < count <= 2**63 - 1:
                return OutputLimitExceeded(count, limit)
            return RequestFailure('invalid_response', provider)
        status = reported.get('status')
        if (set(reported) <= {'code', 'status', 'provider_code', 'request_id', 'connection_cause',
                              'subscription_event', 'subscription_code'} and isinstance(code, str) and code in _DETAILS
                and ('status' not in reported or type(status) is int and 100 <= status <= 599)):
            return RequestFailure(code, provider, status, provider_code=reported.get('provider_code'),
                                  request_id=reported.get('request_id'), connection_cause=reported.get('connection_cause'),
                                  subscription_event=reported.get('subscription_event'),
                                  subscription_code=reported.get('subscription_code'))
    return RequestFailure('provider_worker_exit', provider)
