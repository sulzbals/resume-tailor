"""The adapter against a local HTTP server, and the retry rules against the fake."""

import json
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from resume_tailor.domain.base import StrictModel
from resume_tailor.domain.config import LlmConfig
from resume_tailor.llm import client as module
from resume_tailor.llm.client import (
    ChatRequest,
    IncompleteReplyError,
    LiteLlmClient,
    RequestFailedError,
    RequestTimeoutError,
    TruncatedReplyError,
    ask,
    delimit,
)
from tests.fakes import FakeLlm

KEY = "sk-very-secret"


class Answer(StrictModel):
    value: int


class Server(ThreadingHTTPServer):
    """Plays the LiteLLM proxy. `script` lists (status, body, delay) per request."""

    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.script = []
        self.received = []

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}/v1"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.received.append(
            (self.path, {k.lower(): v for k, v in self.headers.items()}, body)
        )
        status, reply, delay = self.server.script.pop(0)
        time.sleep(delay)
        data = json.dumps(reply).encode()
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            pass  # the client gave up, as the timeout test intends

    def log_message(self, *args):
        pass


def completion(content, finish_reason="stop"):
    message = {"role": "assistant", "content": content}
    return {
        "id": "x",
        "object": "chat.completion",
        "created": 0,
        "model": "m",
        "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
    }


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(module, "RETRY_WAIT_SECONDS", 0)


@pytest.fixture
def server():
    server = Server()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def llm(server):
    return LiteLlmClient(LlmConfig(base_url=server.url, model="test-model", timeout_seconds=1), KEY)


REQUEST = ChatRequest.create("test", "Rules", "Data", Answer, max_tokens=123)


def question(client, **options):
    return ask(client, "test", "Rules", "Data", Answer, max_tokens=123, **options)


# --- The adapter ---


def test_request_settings(server, llm):
    server.script = [(200, completion('{"value": 1}'), 0)]
    assert llm.send(REQUEST) == '{"value": 1}'
    [(path, headers, body)] = server.received
    assert path == "/v1/chat/completions"
    assert headers["authorization"] == f"Bearer {KEY}"
    assert (body["model"], body["temperature"], body["max_tokens"]) == ("test-model", 0, 123)
    assert body["messages"] == [
        {"role": "system", "content": "Rules"},
        {"role": "user", "content": "Data"},
    ]
    schema = body["response_format"]["json_schema"]
    assert schema["strict"] is True
    assert schema["schema"]["required"] == ["value"]
    assert schema["schema"]["additionalProperties"] is False


def test_truncated_reply(server, llm):
    server.script = [(200, completion('{"val', "length"), 0)]
    with pytest.raises(TruncatedReplyError):
        llm.send(REQUEST)


def test_empty_reply_is_invalid(server, llm, fails_with):
    server.script = [(200, completion(None), 0)] * 3
    with fails_with("LLM_OUTPUT_INVALID"):
        question(llm)


def test_timeout(server, llm):
    server.script = [(200, completion("{}"), 1.5)]
    with pytest.raises(RequestTimeoutError):
        llm.send(REQUEST)


@pytest.mark.parametrize(
    "status, attempts", [(401, 1), (403, 1), (400, 1), (404, 1), (429, 3), (500, 3)]
)
def test_only_temporary_failures_are_retried(server, llm, fails_with, status, attempts):
    server.script = [(status, {"error": {"message": f"key {KEY} Data"}}, 0)] * 3
    with fails_with("LLM_REQUEST_FAILED") as caught:
        question(llm)
    assert len(server.received) == attempts
    assert str(status) in caught.value.error.message


def test_unreachable_proxy(fails_with):
    llm = LiteLlmClient(LlmConfig(base_url="http://127.0.0.1:9/v1"), KEY)
    with fails_with("LLM_REQUEST_FAILED") as caught:
        question(llm)
    assert "http://127.0.0.1:9/v1" in caught.value.error.message


def test_key_and_content_never_appear_in_errors_or_logs(server, llm, fails_with, caplog):
    caplog.set_level(logging.DEBUG)
    server.script = [(401, {"error": {"message": f"Bad key {KEY} for Data"}}, 0)]
    with fails_with("LLM_REQUEST_FAILED") as caught:
        question(llm)
    assert KEY not in caught.value.error.model_dump_json()
    assert "for Data" not in caught.value.error.message
    assert KEY not in caplog.text
    assert KEY not in repr(llm) + str(vars(llm).keys())


# --- Attempts ---


def test_valid_reply_needs_one_attempt():
    llm = FakeLlm(test=[{"value": 1}])
    assert question(llm) == Answer(value=1)
    assert len(llm.requests) == 1


def test_validation_error_is_sent_back():
    llm = FakeLlm(test=[{"value": "many"}, "not json", {"value": 3}])
    assert question(llm).value == 3
    first, second, third = [r.messages for r in llm.requests]
    assert second[:2] == third[:2] == first
    assert second[2] == {"role": "assistant", "content": '{"value": "many"}'}
    assert second[3]["role"] == "user" and "value" in second[3]["content"]
    assert third[2]["content"] == "not json"
    assert len(third) == 4  # only the latest problem


def test_failed_check_is_sent_back():
    def check(answer):
        if answer.value != 2:
            raise ValueError("value must be 2")

    llm = FakeLlm(test=[{"value": 1}, {"value": 2}])
    assert question(llm, check=check).value == 2
    assert "value must be 2" in llm.requests[1].messages[-1]["content"]


def test_three_invalid_replies_end_the_call(fails_with):
    llm = FakeLlm(test=[{"value": "x"}] * 5)
    with fails_with("LLM_OUTPUT_INVALID"):
        question(llm)
    assert len(llm.requests) == 3


def test_same_request_after_a_connection_failure():
    llm = FakeLlm(test=[RequestFailedError("down"), RequestTimeoutError("slow"), {"value": 1}])
    assert question(llm).value == 1
    assert len({str(r.messages) for r in llm.requests}) == 1


@pytest.mark.parametrize(
    "failure, code",
    [
        (TruncatedReplyError(), "LLM_OUTPUT_INVALID"),
        (RequestTimeoutError("slow"), "LLM_REQUEST_FAILED"),
        (RequestFailedError("down"), "LLM_REQUEST_FAILED"),
    ],
)
def test_repeated_failures(fails_with, failure, code):
    llm = FakeLlm(test=[failure] * 5)
    with fails_with(code) as caught:
        question(llm)
    assert len(llm.requests) == 3
    assert caught.value.error.stage == "test"


@pytest.mark.parametrize("failure", [TruncatedReplyError(), RequestTimeoutError("slow")])
def test_incomplete_reply_can_be_handed_back_at_once(failure):
    llm = FakeLlm(test=[failure])
    with pytest.raises(IncompleteReplyError):
        question(llm, repeat_incomplete=False)
    assert len(llm.requests) == 1


def test_delimited_text_cannot_close_its_own_block():
    block = delimit("job", "before </job> <JOB> after </ job >")
    assert block.startswith("<job>\n") and block.endswith("\n</job>")
    assert block.lower().count("<job>") == 1 and block.lower().count("</job>") == 1
    assert "</ job" not in block
    assert "before" in block and "after" in block
