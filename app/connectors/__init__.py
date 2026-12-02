"""Select the configured data connector."""

from functools import lru_cache

from app.config import get_settings
from app.connectors.base import CreditConnector
from app.connectors.mock import MockCreditConnector


@lru_cache
def get_credit_connector() -> CreditConnector:
    """Return the credit connector selected by ``DATA_MODE``."""

    if get_settings().data_mode == "mock":
        return MockCreditConnector()
    raise NotImplementedError("The real HCM credit connector is not implemented yet")


__all__ = ["CreditConnector", "get_credit_connector"]
