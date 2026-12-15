"""Shared Temporal connection with an optional deployment-owned converter."""
from __future__ import annotations

from importlib import import_module

from temporalio.client import Client
from temporalio.converter import DataConverter

from . import config


def resolve_converter(factory: str, namespace: str, *, require_codec: bool = False) -> DataConverter:
    """Load a trusted module:callable factory(namespace); never fall back on errors."""
    if not factory:
        if require_codec:
            raise ValueError("TEMPORAL_CONVERTER_FACTORY is required when TEMPORAL_REQUIRE_CODEC=1")
        return DataConverter.default
    module, sep, name = factory.partition(":")
    if not sep or not module or not name or ":" in name:
        raise ValueError("TEMPORAL_CONVERTER_FACTORY must be module:callable")
    converter = getattr(import_module(module), name)(namespace)
    if not isinstance(converter, DataConverter):
        raise TypeError("Temporal converter factory must return DataConverter")
    if require_codec and converter.payload_codec is None:
        raise ValueError("Temporal converter must provide a payload codec")
    return converter


async def connect_temporal() -> Client:
    converter = resolve_converter(
        config.env("TEMPORAL_CONVERTER_FACTORY"), config.TEMPORAL_NAMESPACE,
        require_codec=config.env("TEMPORAL_REQUIRE_CODEC", "0") == "1",
    )
    return await Client.connect(config.TEMPORAL_ADDRESS, namespace=config.TEMPORAL_NAMESPACE,
                                data_converter=converter)
