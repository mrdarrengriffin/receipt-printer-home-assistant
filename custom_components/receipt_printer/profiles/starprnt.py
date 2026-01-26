"""StarPRNT printer profile.

This profile implements the StarPRNT command set for Star Micronics thermal printers.
Based on working print server implementation and StarPRNT Command Specifications.

Supported devices:
- mPOP
- mC-Print2, mC-Print3
- mC-Label2, mC-Label3
- TSP100IV, TSP100IV SK
- SM-L200, SM-L300
- SM-S230i (All F/W Ver)
- SM-S220i
- SM-T300i, SM-T400i (F/W Ver 3.0 or later)
- BSC10II
"""

from __future__ import annotations

from typing import Any

from .base import PrinterProfile


class StarPrntProfile(PrinterProfile):
    """StarPRNT printer profile.

    Implements the StarPRNT command set for Star Micronics printers.
    """

    PROFILE_ID = "starprnt"
    PROFILE_NAME = "Star StarPRNT"
    PROFILE_DESCRIPTION = "Star Micronics StarPRNT printers (mPOP, mC-Print2/3, mC-Label2/3, TSP100IV, SM-L200/L300, SM-S220i/S230i, SM-T300i/T400i, BSC10II)"

    # Command constants
    ESC = 0x1B
    GS = 0x1D
    RS = 0x1E
    LF = 0x0A

    def cmd_initialize(self) -> bytes:
        """ESC @ - Initialize printer."""
        return bytes([self.ESC, 0x40])

    def cmd_set_align(self, align: str) -> bytes:
        """ESC GS a n - Specify position alignment.

        IMPORTANT: This is ESC GS a (0x1B 0x1D 0x61), NOT ESC a which is paper feed!

        Args:
            align: 'left' (n=0), 'center' (n=1), 'right' (n=2)
        """
        align_map = {"left": 0, "center": 1, "right": 2}
        n = align_map.get(align, 0)
        return bytes([self.ESC, self.GS, 0x61, n])

    def cmd_set_bold(self, enabled: bool) -> bytes:
        """ESC E n - Select/cancel emphasized printing.

        Uses ESC E 1 to enable, ESC E 0 to disable.
        """
        n = 0x01 if enabled else 0x00
        return bytes([self.ESC, 0x45, n])

    def cmd_set_underline(self, enabled: bool) -> bytes:
        """ESC - n - Select/cancel underline mode."""
        n = 0x01 if enabled else 0x00
        return bytes([self.ESC, 0x2D, n])

    def cmd_set_text_size(self, width: int, height: int) -> bytes:
        """Set text size using ESC W (wide) and ESC h (tall).

        Star printers use separate commands for width and height:
        - ESC W n: 0=normal, 1=double width
        - ESC h n: 0=normal, 1=double height

        Args:
            width: Width multiplier (1=normal, 2+=double width)
            height: Height multiplier (1=normal, 2+=double height)
        """
        result = bytearray()

        # ESC W n - Set/cancel double wide
        wide = 0x01 if width >= 2 else 0x00
        result.extend([self.ESC, 0x57, wide])

        # ESC h n - Set/cancel double tall
        tall = 0x01 if height >= 2 else 0x00
        result.extend([self.ESC, 0x68, tall])

        return bytes(result)

    def cmd_reset_formatting(self) -> bytes:
        """Reset all formatting to defaults."""
        result = bytearray()

        # Reset alignment to left
        result.extend([self.ESC, self.GS, 0x61, 0x00])

        # Reset bold
        result.extend([self.ESC, 0x45, 0x00])

        # Reset underline
        result.extend([self.ESC, 0x2D, 0x00])

        # Reset size (wide off, tall off)
        result.extend([self.ESC, 0x57, 0x00])
        result.extend([self.ESC, 0x68, 0x00])

        return bytes(result)

    def cmd_text(self, text: str) -> bytes:
        """Encode text for printing using CP437."""
        try:
            return text.encode("cp437")
        except UnicodeEncodeError:
            return text.encode("cp437", errors="replace")

    def cmd_feed(self, lines: int) -> bytes:
        """Feed paper using line feed characters."""
        return bytes([self.LF] * min(255, max(1, lines)))

    def cmd_cut(self) -> bytes:
        """ESC d n - Paper cutter instruction.

        n=3: Paper feed to cutting position, then partial cut.
        This is the safest option that works on all cutter types.
        """
        # ESC d 3 - Feed to cutting position, then partial cut
        # Matches working API: ESC + b'd\x03'
        return bytes([self.ESC, 0x64, 0x03])

    def cmd_qr_code(self, data: str, size: int) -> bytes:
        """Print QR code using StarPRNT ESC GS y commands."""
        result = bytearray()

        # ESC GS y S 0 n - Set QR code model (2 = Model 2)
        result.extend([self.ESC, self.GS, 0x79, 0x53, 0x30, 0x02])

        # ESC GS y S 1 n - Set error correction level (0=L 7%)
        result.extend([self.ESC, self.GS, 0x79, 0x53, 0x31, 0x00])

        # ESC GS y S 2 n - Set cell size (1-8 dots)
        cell_size = max(1, min(8, size))
        result.extend([self.ESC, self.GS, 0x79, 0x53, 0x32, cell_size])

        # ESC GS y D 1 m nL nH d1...dk - Set QR code data (auto analysis)
        data_bytes = data.encode("utf-8")
        data_len = len(data_bytes)
        nl = data_len & 0xFF
        nh = (data_len >> 8) & 0xFF
        result.extend([self.ESC, self.GS, 0x79, 0x44, 0x31, 0x00, nl, nh])
        result.extend(data_bytes)

        # ESC GS y P - Print QR code
        result.extend([self.ESC, self.GS, 0x79, 0x50])

        return bytes(result)

    def cmd_barcode(self, data: str, barcode_type: str) -> bytes:
        """Print barcode using StarPRNT ESC b command.

        ESC b n1 n2 n3 n4 d1...dk RS
        """
        # Barcode type mapping
        type_map = {
            "UPC-E": 0,
            "UPC-A": 1,
            "EAN8": 2,
            "EAN13": 3,
            "CODE39": 4,
            "ITF": 5,
            "CODE128": 6,
            "CODE93": 7,
            "NW-7": 8,
            "CODABAR": 8,
        }
        bc_type = type_map.get(barcode_type.upper(), 6)  # Default to CODE128

        result = bytearray()

        # ESC b n1 n2 n3 n4 d1...dk RS
        # n1 = barcode type
        # n2 = 2 (HRI below barcode)
        # n3 = 2 (module width)
        # n4 = 50 (height in dots)
        result.extend([self.ESC, 0x62, bc_type, 0x02, 0x02, 50])
        result.extend(data.encode("ascii", errors="ignore"))
        result.append(self.RS)  # RS terminates data

        return bytes(result)

    def cmd_image(self, image_data: bytes, width: int, height: int) -> bytes:
        """Print raster image using ESC GS S command.

        ESC GS S m xL xH yL yH n d1...dk
        m = 1: Monochrome (1 bit per dot)
        xL, xH = width in bytes (xL + xH * 256)
        yL, yH = height in dots (yL + yH * 256)
        n = 0: Black
        """
        width_bytes = (width + 7) // 8
        xl = width_bytes & 0xFF
        xh = (width_bytes >> 8) & 0xFF
        yl = height & 0xFF
        yh = (height >> 8) & 0xFF

        # m=1: Monochrome, n=0: Black
        header = bytes([self.ESC, self.GS, 0x53, 0x01, xl, xh, yl, yh, 0x00])
        return header + image_data

    def cmd_status_request(self) -> bytes | None:
        """ESC RS a n - Request ASB status."""
        return bytes([self.ESC, self.RS, 0x61, 0x00])

    def parse_status(self, response: bytes) -> dict[str, Any]:
        """Parse StarPRNT ASB status response."""
        if not response or len(response) < 1:
            return {
                "online": False,
                "paper": True,
                "cover": True,
                "error": "No response",
            }

        status = response[0] if response else 0
        return {
            "online": True,
            "paper": not bool(status & 0x08),
            "cover": not bool(status & 0x04),
            "error": None if not (status & 0x20) else "Printer error",
        }
