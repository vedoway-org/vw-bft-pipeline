import dataclasses
from unittest.mock import AsyncMock

import pytest
from temporalio.converter import DataConverter, PayloadCodec

from bftbox import temporal_client as tc


class ExampleCodec(PayloadCodec):
    """Test double, not an encryption implementation."""

    async def encode(self, payloads):
        return list(payloads)

    async def decode(self, payloads):
        return list(payloads)


def example_factory(namespace):
    assert namespace == "test-namespace"
    return dataclasses.replace(DataConverter.default, payload_codec=ExampleCodec())


def no_codec_factory(namespace):
    return DataConverter.default


def invalid_factory(namespace):
    return None


def test_default_compatible():
    assert tc.resolve_converter("", "default") is DataConverter.default


@pytest.mark.parametrize("factory, error", [
    ("", ValueError), ("bad-format", ValueError), ("missing_module_xyz:factory", ModuleNotFoundError),
    (__name__ + ":no_codec_factory", ValueError), (__name__ + ":invalid_factory", TypeError),
])
def test_required_converter_fails_closed(factory, error):
    with pytest.raises(error):
        tc.resolve_converter(factory, "test-namespace", require_codec=True)


@pytest.mark.asyncio
async def test_shared_client_passes_namespace_and_converter(monkeypatch):
    monkeypatch.setattr(tc.config, "TEMPORAL_NAMESPACE", "test-namespace")
    monkeypatch.setattr(tc.config, "TEMPORAL_ADDRESS", "localhost:7233")
    monkeypatch.setenv("TEMPORAL_CONVERTER_FACTORY", __name__ + ":example_factory")
    monkeypatch.setenv("TEMPORAL_REQUIRE_CODEC", "1")
    connect = AsyncMock()
    monkeypatch.setattr(tc.Client, "connect", connect)
    await tc.connect_temporal()
    args, kwargs = connect.call_args
    assert args == ("localhost:7233",)
    assert kwargs["namespace"] == "test-namespace"
    assert isinstance(kwargs["data_converter"].payload_codec, ExampleCodec)


@pytest.mark.asyncio
async def test_invalid_configuration_never_connects(monkeypatch):
    monkeypatch.delenv("TEMPORAL_CONVERTER_FACTORY", raising=False)
    monkeypatch.setenv("TEMPORAL_REQUIRE_CODEC", "1")
    connect = AsyncMock()
    monkeypatch.setattr(tc.Client, "connect", connect)
    with pytest.raises(ValueError):
        await tc.connect_temporal()
    connect.assert_not_called()
