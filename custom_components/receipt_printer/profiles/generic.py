"""Generic ESC/POS printer profile.

This profile implements standard ESC/POS commands that work with most
thermal receipt printers including Epson, Bixolon, Citizen, and many others.
"""

from __future__ import annotations

from typing import Any

from .base import PrinterProfile


class GenericEscPosProfile(PrinterProfile):
    """Generic ESC/POS printer profile.

    Implements standard ESC/POS commands compatible with most thermal printers.
    """

    PROFILE_ID = "generic"
    PROFILE_NAME = "Generic ESC/POS"
    PROFILE_DESCRIPTION = "Standard ESC/POS commands (Epson, Bixolon, Citizen, etc.)"

    # ESC/POS command constants
    ESC = 0x1B  # Escape
    GS = 0x1D   # Group Separator
    LF = 0x0A   # Line Feed

    def cmd_initialize(self) -> bytes:
        """ESC @ - Initialize printer."""
        return bytes([self.ESC, 0x40])

    def cmd_set_align(self, align: str) -> bytes:
        """ESC a n - Set justification."""
        align_map = {"left": 0, "center": 1, "right": 2}
        n = align_map.get(align, 0)
        return bytes([self.ESC, 0x61, n])

    def cmd_set_bold(self, enabled: bool) -> bytes:
        """ESC E n - Turn emphasized mode on/off."""
        return bytes([self.ESC, 0x45, 1 if enabled else 0])

    def cmd_set_underline(self, enabled: bool) -> bytes:
        """ESC - n - Turn underline mode on/off."""
        return bytes([self.ESC, 0x2D, 1 if enabled else 0])

    def cmd_set_text_size(self, width: int, height: int) -> bytes:
        """GS ! n - Select character size."""
        # n = (width-1) << 4 | (height-1)
        # width and height are 1-8, stored as 0-7
        w = max(0, min(7, width - 1))
        h = max(0, min(7, height - 1))
        n = (w << 4) | h
        return bytes([self.GS, 0x21, n])

    def cmd_reset_formatting(self) -> bytes:
        """Reset all formatting to defaults."""
        return (
            self.cmd_set_align("left")
            + self.cmd_set_bold(False)
            + self.cmd_set_underline(False)
            + self.cmd_set_text_size(1, 1)
        )

    def cmd_text(self, text: str) -> bytes:
        """Encode text for printing."""
        # Use CP437 encoding (standard for ESC/POS)
        # Fall back to replacing unencodable characters
        try:
            return text.encode("cp437")
        except UnicodeEncodeError:
            return text.encode("cp437", errors="replace")

    def cmd_feed(self, lines: int) -> bytes:
        """ESC d n - Print and feed n lines."""
        return bytes([self.ESC, 0x64, min(255, max(0, lines))])

    def cmd_cut(self) -> bytes:
        """GS V m - Cut paper."""
        # GS V 66 0 - Feed and full cut (most compatible)
        return bytes([self.GS, 0x56, 0x42, 0x00])

    def cmd_qr_code(self, data: str, size: int) -> bytes:
        """Print QR code using GS ( k commands."""
        result = bytearray()

        # QR Code model (Model 2)
        # GS ( k pL pH cn fn n
        result.extend([self.GS, 0x28, 0x6B, 0x04, 0x00, 0x31, 0x41, 0x32, 0x00])

        # QR Code module size
        # GS ( k pL pH cn fn n
        size = max(1, min(16, size))
        result.extend([self.GS, 0x28, 0x6B, 0x03, 0x00, 0x31, 0x43, size])

        # QR Code error correction level (L=48, M=49, Q=50, H=51)
        result.extend([self.GS, 0x28, 0x6B, 0x03, 0x00, 0x31, 0x45, 0x31])

        # Store QR code data
        # GS ( k pL pH cn fn m d1...dk
        data_bytes = data.encode("utf-8")
        data_len = len(data_bytes) + 3
        pl = data_len & 0xFF
        ph = (data_len >> 8) & 0xFF
        result.extend([self.GS, 0x28, 0x6B, pl, ph, 0x31, 0x50, 0x30])
        result.extend(data_bytes)

        # Print QR code
        # GS ( k pL pH cn fn m
        result.extend([self.GS, 0x28, 0x6B, 0x03, 0x00, 0x31, 0x51, 0x30])

        return bytes(result)

    def cmd_barcode(self, data: str, barcode_type: str) -> bytes:
        """Print barcode using GS k commands."""
        result = bytearray()

        # Barcode type mapping to function B codes
        type_map = {
            "UPC-A": 65,
            "UPC-E": 66,
            "EAN13": 67,
            "EAN8": 68,
            "CODE39": 69,
            "ITF": 70,
            "CODABAR": 71,
            "CODE93": 72,
            "CODE128": 73,
        }
        bc_type = type_map.get(barcode_type.upper(), 73)  # Default to CODE128

        # Set barcode height (GS h n)
        result.extend([self.GS, 0x68, 80])  # 80 dots height

        # Set barcode width (GS w n)
        result.extend([self.GS, 0x77, 2])  # Width multiplier 2

        # Set HRI position (GS H n) - print below barcode
        result.extend([self.GS, 0x48, 2])

        # Print barcode (GS k m n d1...dn)
        data_bytes = data.encode("ascii", errors="ignore")
        result.extend([self.GS, 0x6B, bc_type, len(data_bytes)])
        result.extend(data_bytes)

        return bytes(result)

    def cmd_status_request(self) -> bytes | None:
        """DLE EOT n - Real-time status transmission."""
        # Request paper sensor status
        return bytes([0x10, 0x04, 0x01])

    def parse_status(self, response: bytes) -> dict[str, Any]:
        """Parse DLE EOT status response."""
        if not response:
            return {
                "online": False,
                "paper": True,
                "cover": True,
                "error": "No response",
            }

        status_byte = response[0] if response else 0
        return {
            "online": True,
            "paper": not bool(status_byte & 0x0C),  # Bits 2,3 = paper end
            "cover": not bool(status_byte & 0x04),  # Bit 2 = cover open
            "error": None,
        }
