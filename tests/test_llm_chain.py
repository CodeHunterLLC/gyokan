import pytest

from parallel_reader.llm.base import LLMError, QuotaError, TransportError
from parallel_reader.llm.chain import ChainClient
from parallel_reader.llm.mock import FailingMock, QuotaAfterNMock, StaticMock


def test_first_client_wins():
    chain = ChainClient([StaticMock("a", name="m1"), StaticMock("b", name="m2")])
    text, source = chain.generate_with_source("x")
    assert (text, source) == ("a", "m1")


def test_fallback_on_transport_error():
    chain = ChainClient([FailingMock(TransportError, name="down"),
                         StaticMock("b", name="m2")])
    assert chain.generate_with_source("x") == ("b", "m2")


def test_fallback_on_quota_then_success():
    chain = ChainClient([QuotaAfterNMock(StaticMock("a"), 0),
                         StaticMock("b", name="m2")])
    assert chain.generate_with_source("x")[0] == "b"


def test_all_failed_with_quota_raises_quota():
    chain = ChainClient([QuotaAfterNMock(StaticMock("a"), 0),
                         FailingMock(TransportError)])
    with pytest.raises(QuotaError):
        chain.generate_with_source("x")


def test_all_failed_without_quota_raises_llmerror():
    chain = ChainClient([FailingMock(TransportError), FailingMock(TransportError)])
    with pytest.raises(LLMError):
        chain.generate_with_source("x")
