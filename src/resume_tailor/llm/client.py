"""The only code that talks to the model, plus the rules for repeating a failed call."""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any, Protocol, TypeVar

import openai
from pydantic import ValidationError

from resume_tailor.domain.base import StrictModel
from resume_tailor.domain.config import LlmConfig
from resume_tailor.domain.run import ErrorCode, ResumeTailorError
from resume_tailor.yaml_io import describe

MAX_ATTEMPTS = 3
RETRY_WAIT_SECONDS = 1.0

Reply = TypeVar("Reply", bound=StrictModel)


@dataclass(frozen=True)
class ChatRequest:
    stage: str
    messages: list[dict[str, str]]
    schema: dict[str, Any]
    max_tokens: int

    @classmethod
    def create(
        cls, stage: str, system: str, user: str, reply_type: type[StrictModel], max_tokens: int
    ) -> "ChatRequest":
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        return cls(stage, messages, reply_type.model_json_schema(), max_tokens)


class TruncatedReplyError(Exception):
    """The reply reached its token limit."""


class RequestFailedError(Exception):
    """No reply arrived. The message never contains the key or any request content."""

    def __init__(self, message: str, temporary: bool = True) -> None:
        super().__init__(message)
        self.temporary = temporary


class RequestTimeoutError(RequestFailedError):
    pass


class IncompleteReplyError(ResumeTailorError):
    """A truncated or timed-out call that the caller may divide into smaller ones."""


class LlmClient(Protocol):
    def send(self, request: ChatRequest) -> str:
        """Return the reply text, or raise one of the errors above."""


class LiteLlmClient:
    def __init__(self, config: LlmConfig, api_key: str) -> None:
        self._config = config
        # Retries are handled by ask(), so that they can differ from the first attempt.
        self._openai = openai.OpenAI(
            base_url=config.base_url,
            api_key=api_key,
            timeout=config.timeout_seconds,
            max_retries=0,
        )

    def send(self, request: ChatRequest) -> str:
        try:
            completion = self._openai.chat.completions.create(
                model=self._config.model,
                messages=request.messages,
                temperature=0,
                max_tokens=request.max_tokens,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": request.stage,
                        "strict": True,
                        "schema": request.schema,
                    },
                },
            )
        except openai.APITimeoutError:
            raise RequestTimeoutError(
                f"no reply within {self._config.timeout_seconds} seconds"
            ) from None
        except openai.APIConnectionError:
            raise RequestFailedError(f"cannot connect to {self._config.base_url}") from None
        except openai.APIStatusError as error:
            # The proxy's own message can repeat the key or the prompt, so it is left out.
            raise self._status_error(error.status_code) from None
        except openai.APIError:
            raise RequestFailedError("the proxy sent a response that could not be read") from None

        if not completion.choices:
            return ""
        if completion.choices[0].finish_reason == "length":
            raise TruncatedReplyError
        return completion.choices[0].message.content or ""

    def _status_error(self, status: int) -> RequestFailedError:
        hint = {
            401: "check LITELLM_API_KEY",
            403: f"the key may not use model '{self._config.model}'",
            400: f"the proxy rejected the request; check llm.model '{self._config.model}'",
            404: f"check llm.base_url and llm.model '{self._config.model}'",
        }.get(status, "the proxy or model reported an error")
        temporary = status in (408, 409, 429) or status >= 500
        return RequestFailedError(f"HTTP {status}: {hint}", temporary)


def ask[Reply: StrictModel](
    client: LlmClient,
    stage: str,
    system: str,
    user: str,
    reply_type: type[Reply],
    max_tokens: int,
    check: Callable[[Reply], None] | None = None,
    repeat_incomplete: bool = True,
) -> Reply:
    """Return a valid reply within three attempts.

    `check` raises ValueError for a reply that fits the schema but is still wrong. With
    `repeat_incomplete=False`, a truncated or timed-out call raises IncompleteReplyError at once.
    """
    first = ChatRequest.create(stage, system, user, reply_type, max_tokens)
    request = first
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            text = client.send(request)
            reply = reply_type.model_validate_json(text)
            if check:
                check(reply)
            return reply
        except TruncatedReplyError:
            incomplete = True
            code = ErrorCode.LLM_OUTPUT_INVALID
            problem = f"the reply was cut off at {max_tokens} tokens"
            request = _with_correction(first, None, problem + ". Give a shorter reply.")
        except RequestFailedError as error:
            incomplete = isinstance(error, RequestTimeoutError)
            code = ErrorCode.LLM_REQUEST_FAILED
            problem = str(error)
            if not error.temporary:
                raise ResumeTailorError(code, stage, f"The model call failed: {problem}") from None
        except ValueError as error:  # includes ValidationError
            incomplete = False
            code = ErrorCode.LLM_OUTPUT_INVALID
            problem = describe(error) if isinstance(error, ValidationError) else str(error)
            request = _with_correction(first, text, problem)

        if incomplete and not repeat_incomplete:
            raise IncompleteReplyError(code, stage, f"The model call failed: {problem}")
        if code == ErrorCode.LLM_REQUEST_FAILED and attempt < MAX_ATTEMPTS:
            time.sleep(RETRY_WAIT_SECONDS * attempt)
    raise ResumeTailorError(
        code, stage, f"The model call failed after {MAX_ATTEMPTS} attempts. Last problem: {problem}"
    )


def _with_correction(first: ChatRequest, reply: str | None, problem: str) -> ChatRequest:
    """The original request plus the latest problem. Identical retries give identical replies."""
    correction = f"Your previous reply was not valid: {problem}\nReply again and correct this."
    messages = [*first.messages]
    if reply:
        messages.append({"role": "assistant", "content": reply})
    messages.append({"role": "user", "content": correction})
    return replace(first, messages=messages)


def delimit(tag: str, text: str) -> str:
    """Wrap untrusted text in tags that the text itself cannot open or close."""
    cleaned = re.sub(rf"<\s*/?\s*{tag}\s*>", f"[{tag}]", text, flags=re.IGNORECASE)
    return f"<{tag}>\n{cleaned.strip()}\n</{tag}>"
