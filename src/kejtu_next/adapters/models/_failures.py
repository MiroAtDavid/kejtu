"""User-facing model errors. Only known reasons and numeric observations cross the pipe."""
import json

from ...core.records import Failure, OutputLimitExceeded


_DETAILS = {
    'provider_limit': 'The model exceeded the saved output limit for this call. Check Settings → Models → Advanced.',
    'provider_usage_missing': '{provider} finished without reporting an output token count. Kejtu could not check the per-call limit and stopped before running any tools from this response.',
    'chatgpt_usage_limit': 'The ChatGPT usage limit for this plan or app was reached. Check Manage ChatGPT usage in Settings → Models.',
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
    'provider_auth': '{provider} rejected the credentials. Check the connection in Settings → Models.',
    'provider_balance': '{provider} reports insufficient credit or billing quota. Check the provider account.',
    'provider_rate_limit': '{provider} is limiting requests. Wait before continuing.',
    'provider_service_error': '{provider} reported a service error. Try again later.',
    'provider_service_timeout': '{provider} timed out handling this request. Try again later.',
    'provider_connection': 'The connection to {provider} failed before Kejtu received a complete response. Check connectivity before continuing.',
    'provider_network_timeout': 'Kejtu timed out waiting for {provider} to respond.',
    'provider_interrupted': '{provider} stopped before delivering a complete response.',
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
    'image_input_unavailable': 'Image input is invalid or unavailable for this model. Use a supported PNG/JPEG with a supported Claude or OpenAI model, or DeepSeek Flash.',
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


class RequestFailure(Failure):
    def __init__(self, code, provider, status=None):
        self.status = status
        detail = _DETAILS[code].format(provider=provider)
        if status is not None:
            detail += f' (HTTP {status})'
        super().__init__(code, detail)


def subscription_failure(code, status=None):
    reason = _CHATGPT_CODES.get(code) if isinstance(code, str) else None
    if reason is None:
        reason = {401: 'chatgpt_authorization', 403: 'chatgpt_permission',
                  408: 'provider_service_timeout', 429: 'provider_rate_limit',
                  504: 'provider_service_timeout'}.get(status)
    if reason is None:
        reason = 'provider_service_error' if status is not None and 500 <= status < 600 else 'chatgpt_request'
    return RequestFailure(reason, 'ChatGPT', status)


def failure_record(error):
    if isinstance(error, OutputLimitExceeded):
        return {'code': error.code, 'output_tokens': error.output_tokens}
    if isinstance(error, RequestFailure) and error.status is not None:
        return {'code': error.code, 'status': error.status}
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
        if code == 'provider_limit' and set(reported) == {'code', 'output_tokens'}:
            count = reported['output_tokens']
            if type(count) is int and limit < count <= 2**63 - 1:
                return OutputLimitExceeded(count, limit)
            return RequestFailure('invalid_response', provider)
        status = reported.get('status')
        if (set(reported) == {'code', 'status'} and isinstance(code, str) and code in _DETAILS
                and type(status) is int and 100 <= status <= 599):
            return RequestFailure(code, provider, status)
    return RequestFailure('provider_worker_exit', provider)
