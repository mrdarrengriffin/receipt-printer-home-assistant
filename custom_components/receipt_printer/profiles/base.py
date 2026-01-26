"""Base printer profile for Receipt Printer integration.

Contributors: To add support for a new printer, create a new file in this
directory and implement a class that inherits from PrinterProfile.
Override the methods to generate the correct byte sequences for your printer.

Example:
    from .base import PrinterProfile

    class MyPrinterProfile(PrinterProfile):
        PROFILE_ID = "my_printer"
        PROFILE_NAME = "My Printer Brand"
        PROFILE_DESCRIPTION = "Support for My Printer Brand thermal printers"

        def cmd_cut(self) -> bytes:
            return b'\\x1d\\x56\\x00'  # Your printer's cut command

Then register it in __init__.py:
    from .my_printer import MyPrinterProfile
    PROFILES["my_printer"] = MyPrinterProfile
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class PrinterProfile(ABC):
    """Abstract base class for printer profiles.

    Each profile defines how to generate ESC/POS or proprietary commands
    for a specific printer brand/model.
    """

    # Override these in subclasses
    PROFILE_ID: str = "base"
    PROFILE_NAME: str = "Base Profile"
    PROFILE_DESCRIPTION: str = "Abstract base profile"

    def __init__(self, width: int = 48) -> None:
        """Initialize the profile.

        Args:
            width: Paper width in characters (typically 32 for 58mm, 48 for 80mm)
        """
        self.width = width

    @classmethod
    def get_info(cls) -> dict[str, str]:
        """Get profile metadata."""
        return {
            "id": cls.PROFILE_ID,
            "name": cls.PROFILE_NAME,
            "description": cls.PROFILE_DESCRIPTION,
        }

    # =========================================================================
    # Initialization Commands
    # =========================================================================

    @abstractmethod
    def cmd_initialize(self) -> bytes:
        """Return bytes to initialize/reset the printer."""

    # =========================================================================
    # Text Formatting Commands
    # =========================================================================

    @abstractmethod
    def cmd_set_align(self, align: str) -> bytes:
        """Return bytes to set text alignment.

        Args:
            align: One of 'left', 'center', 'right'
        """

    @abstractmethod
    def cmd_set_bold(self, enabled: bool) -> bytes:
        """Return bytes to enable/disable bold text."""

    @abstractmethod
    def cmd_set_underline(self, enabled: bool) -> bytes:
        """Return bytes to enable/disable underline."""

    @abstractmethod
    def cmd_set_text_size(self, width: int, height: int) -> bytes:
        """Return bytes to set text size multiplier.

        Args:
            width: Width multiplier (1-8)
            height: Height multiplier (1-8)
        """

    @abstractmethod
    def cmd_reset_formatting(self) -> bytes:
        """Return bytes to reset all text formatting to defaults."""

    # =========================================================================
    # Print Commands
    # =========================================================================

    @abstractmethod
    def cmd_text(self, text: str) -> bytes:
        """Return bytes to print text.

        Args:
            text: The text to print (should handle encoding)
        """

    @abstractmethod
    def cmd_feed(self, lines: int) -> bytes:
        """Return bytes to feed paper.

        Args:
            lines: Number of lines to feed
        """

    @abstractmethod
    def cmd_cut(self) -> bytes:
        """Return bytes to cut the paper."""

    # =========================================================================
    # Graphics Commands
    # =========================================================================

    @abstractmethod
    def cmd_qr_code(self, data: str, size: int) -> bytes:
        """Return bytes to print a QR code.

        Args:
            data: The data to encode
            size: QR code module size (1-16)
        """

    @abstractmethod
    def cmd_barcode(self, data: str, barcode_type: str) -> bytes:
        """Return bytes to print a barcode.

        Args:
            data: The data to encode
            barcode_type: Type of barcode (CODE128, EAN13, etc.)
        """

    def cmd_image(self, image_data: bytes, width: int, height: int) -> bytes:
        """Return bytes to print raster image data.

        Args:
            image_data: Raw bitmap data (1 bit per pixel)
            width: Image width in pixels
            height: Image height in pixels

        Note: Image processing (loading, resizing, dithering) should be done
        by the caller. This method just wraps the raw bitmap in printer commands.
        """
        # Default implementation uses standard ESC/POS raster graphics
        # Subclasses can override for printer-specific image commands
        return self._default_raster_image(image_data, width, height)

    def _default_raster_image(
        self, image_data: bytes, width: int, height: int
    ) -> bytes:
        """Default ESC/POS raster image implementation."""
        # GS v 0 - Print raster bit image
        # Format: GS v 0 m xL xH yL yH d1...dk
        # m = 0 (normal), 1 (double width), 2 (double height), 3 (quadruple)
        width_bytes = (width + 7) // 8  # Round up to nearest byte
        xl = width_bytes & 0xFF
        xh = (width_bytes >> 8) & 0xFF
        yl = height & 0xFF
        yh = (height >> 8) & 0xFF

        header = bytes([0x1D, 0x76, 0x30, 0x00, xl, xh, yl, yh])
        return header + image_data

    # =========================================================================
    # Status Commands (optional - not all printers support)
    # =========================================================================

    def cmd_status_request(self) -> bytes | None:
        """Return bytes to request printer status, or None if not supported."""
        return None

    def parse_status(self, response: bytes) -> dict[str, Any]:
        """Parse status response from printer.

        Args:
            response: Raw bytes received from printer

        Returns:
            Dict with status information (online, paper, cover, error)
        """
        return {
            "online": True,
            "paper": True,
            "cover": True,
            "error": None,
        }
