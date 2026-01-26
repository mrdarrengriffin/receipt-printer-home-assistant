"""Printer profiles for Receipt Printer integration."""

from .base import PrinterProfile
from .generic import GenericEscPosProfile
from .starprnt import StarPrntProfile

PROFILES: dict[str, type[PrinterProfile]] = {
    "generic": GenericEscPosProfile,
    "starprnt": StarPrntProfile,
}


def get_profile(profile_name: str) -> type[PrinterProfile]:
    """Get a printer profile class by name."""
    return PROFILES.get(profile_name, GenericEscPosProfile)


def get_available_profiles() -> list[dict[str, str]]:
    """Get list of available profiles with metadata."""
    return [
        profile_cls.get_info()
        for profile_cls in PROFILES.values()
    ]


__all__ = [
    "PrinterProfile",
    "GenericEscPosProfile",
    "StarPrntProfile",
    "PROFILES",
    "get_profile",
    "get_available_profiles",
]
