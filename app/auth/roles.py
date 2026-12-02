"""Roles returned by the verified HCM identity endpoint."""

from enum import StrEnum


class Role(StrEnum):
    EMPLOYEE = "employee"
    CREDIT_MANAGER = "credit_manager"
    PRODUCT_OWNER = "product_owner"
