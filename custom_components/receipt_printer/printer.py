"""Printer abstraction layer for Receipt Printer integration."""

from __future__ import annotations

import logging
import socket
from abc import ABC, abstractmethod
from typing import Any

from homeassistant.core import HomeAssistant

from .const import (
    ALIGN_LEFT,
    CONF_BT_ADDRESS,
    CONF_CONNECTION_TYPE,
    CONF_HOST,
    CONF_PORT,
    CONF_PRINTER_PROFILE,
    CONF_PRINTER_WIDTH,
    CONF_PRODUCT_ID,
    CONF_USB_INTERFACE,
    CONF_VENDOR_ID,
    CONNECTION_TYPE_BLUETOOTH,
    CONNECTION_TYPE_NETWORK,
    CONNECTION_TYPE_USB,
    DEFAULT_PORT,
    DEFAULT_PRINTER_WIDTH,
    DEFAULT_USB_INTERFACE,
    STATUS_COVER,
    STATUS_ERROR,
    STATUS_ONLINE,
    STATUS_PAPER,
    TEXT_SIZE_DOUBLE,
    TEXT_SIZE_DOUBLE_HEIGHT,
    TEXT_SIZE_DOUBLE_WIDTH,
    TEXT_SIZE_NORMAL,
)
from .profiles import PrinterProfile, get_profile

_LOGGER = logging.getLogger(__name__)


class PrinterError(Exception):
    """Base exception for printer errors."""


class PrinterConnectionError(PrinterError):
    """Exception raised when unable to connect to printer."""


class PrinterNotReadyError(PrinterError):
    """Exception raised when printer is not ready."""


class BasePrinter(ABC):
    """Abstract base class for printer implementations.

    This class handles the connection to the physical printer and uses
    a PrinterProfile to generate the appropriate command bytes.
    """

    def __init__(self, hass: HomeAssistant, config: dict[str, Any]) -> None:
        """Initialize the printer."""
        self.hass = hass
        self.config = config
        self._device = None
        self._width = config.get(CONF_PRINTER_WIDTH, DEFAULT_PRINTER_WIDTH)

        # Load the printer profile
        profile_name = config.get(CONF_PRINTER_PROFILE, "generic")
        profile_class = get_profile(profile_name)
        self._profile: PrinterProfile = profile_class(width=self._width)
        _LOGGER.debug("Using printer profile: %s", profile_name)

    @property
    def profile(self) -> PrinterProfile:
        """Get the printer profile."""
        return self._profile

    @abstractmethod
    async def connect(self) -> None:
        """Connect to the printer."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Disconnect from the printer."""

    @abstractmethod
    async def is_connected(self) -> bool:
        """Check if printer is connected."""

    @abstractmethod
    def _send_raw(self, data: bytes) -> None:
        """Send raw bytes to the printer. Must be implemented by subclass."""

    async def print_text(
        self,
        text: str,
        align: str = ALIGN_LEFT,
        bold: bool = False,
        underline: bool = False,
        text_size: str = TEXT_SIZE_NORMAL,
    ) -> None:
        """Print text with formatting options."""
        await self._execute_print_command(
            self._print_text_sync, text, align, bold, underline, text_size
        )

    async def print_qr(self, data: str, size: int = 8) -> None:
        """Print a QR code."""
        await self._execute_print_command(self._print_qr_sync, data, size)

    async def print_barcode(self, data: str, barcode_type: str = "CODE128") -> None:
        """Print a barcode."""
        await self._execute_print_command(
            self._print_barcode_sync, data, barcode_type
        )

    async def print_image(self, image_path: str) -> None:
        """Print an image."""
        await self._execute_print_command(self._print_image_sync, image_path)

    async def cut(self) -> None:
        """Cut the paper."""
        await self._execute_print_command(self._cut_sync)

    async def feed(self, lines: int = 3) -> None:
        """Feed paper."""
        await self._execute_print_command(self._feed_sync, lines)

    async def get_status(self) -> dict[str, Any]:
        """Get printer status."""
        return await self.hass.async_add_executor_job(self._get_status_sync)

    async def _execute_print_command(self, func, *args) -> None:
        """Execute a print command in the executor."""
        await self.hass.async_add_executor_job(func, *args)

    def _get_text_size(self, text_size: str) -> tuple[int, int]:
        """Convert text size to width/height multipliers."""
        mapping = {
            TEXT_SIZE_NORMAL: (1, 1),
            TEXT_SIZE_DOUBLE_HEIGHT: (1, 2),
            TEXT_SIZE_DOUBLE_WIDTH: (2, 1),
            TEXT_SIZE_DOUBLE: (2, 2),
        }
        return mapping.get(text_size, (1, 1))

    def _print_text_sync(
        self,
        text: str,
        align: str,
        bold: bool,
        underline: bool,
        text_size: str,
    ) -> None:
        """Synchronous text printing implementation using profile."""
        if self._device is None:
            raise PrinterConnectionError("Printer not connected")

        width, height = self._get_text_size(text_size)

        # Build command sequence using profile
        commands = bytearray()
        commands.extend(self._profile.cmd_set_align(align))
        commands.extend(self._profile.cmd_set_bold(bold))
        commands.extend(self._profile.cmd_set_underline(underline))
        commands.extend(self._profile.cmd_set_text_size(width, height))
        commands.extend(self._profile.cmd_text(text))
        if not text.endswith("\n"):
            commands.extend(self._profile.cmd_text("\n"))
        commands.extend(self._profile.cmd_reset_formatting())

        self._send_raw(bytes(commands))

    def _print_qr_sync(self, data: str, size: int) -> None:
        """Synchronous QR code printing implementation using profile."""
        if self._device is None:
            raise PrinterConnectionError("Printer not connected")

        commands = self._profile.cmd_qr_code(data, size)
        self._send_raw(commands)

    def _print_barcode_sync(self, data: str, barcode_type: str) -> None:
        """Synchronous barcode printing implementation using profile."""
        if self._device is None:
            raise PrinterConnectionError("Printer not connected")

        commands = self._profile.cmd_barcode(data, barcode_type)
        self._send_raw(commands)

    def _print_image_sync(self, image_path: str) -> None:
        """Synchronous image printing implementation."""
        if self._device is None:
            raise PrinterConnectionError("Printer not connected")

        # Load and process image
        from PIL import Image

        img = Image.open(image_path)

        # Convert to grayscale then to 1-bit
        img = img.convert("L")  # Grayscale

        # Resize to fit printer width (assuming 8 dots per character)
        max_width = self._width * 8
        if img.width > max_width:
            ratio = max_width / img.width
            new_height = int(img.height * ratio)
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

        # Convert to 1-bit (black and white)
        img = img.convert("1")

        # Convert to raw bitmap bytes
        width_bytes = (img.width + 7) // 8
        image_data = bytearray()

        for y in range(img.height):
            row_data = 0
            bit_count = 0
            for x in range(img.width):
                pixel = img.getpixel((x, y))
                # In PIL "1" mode, 0 is black, 255 is white
                # ESC/POS: 1 bit = print (black), 0 = no print (white)
                if pixel == 0:  # Black pixel
                    row_data |= 1 << (7 - bit_count)
                bit_count += 1
                if bit_count == 8:
                    image_data.append(row_data)
                    row_data = 0
                    bit_count = 0
            # Pad remaining bits in row
            if bit_count > 0:
                image_data.append(row_data)

        # Generate and send image command
        commands = self._profile.cmd_image(bytes(image_data), img.width, img.height)
        self._send_raw(commands)

    def _cut_sync(self) -> None:
        """Synchronous paper cut implementation using profile."""
        if self._device is None:
            raise PrinterConnectionError("Printer not connected")

        commands = self._profile.cmd_cut()
        _LOGGER.debug("Cut command using profile %s: %s", self._profile.PROFILE_ID, commands.hex())
        self._send_raw(commands)

    def _feed_sync(self, lines: int) -> None:
        """Synchronous paper feed implementation using profile."""
        if self._device is None:
            raise PrinterConnectionError("Printer not connected")

        commands = self._profile.cmd_feed(lines)
        self._send_raw(commands)

    def _get_status_sync(self) -> dict[str, Any]:
        """Synchronous status retrieval."""
        status_cmd = self._profile.cmd_status_request()
        if status_cmd is None or self._device is None:
            return {
                STATUS_ONLINE: self._device is not None,
                STATUS_PAPER: True,
                STATUS_COVER: True,
                STATUS_ERROR: None,
            }

        # Send status request and try to read response
        # This is best-effort; many printers don't support status queries
        try:
            self._send_raw(status_cmd)
            response = self._read_response(timeout=1.0)
            parsed = self._profile.parse_status(response)
            return {
                STATUS_ONLINE: parsed.get("online", True),
                STATUS_PAPER: parsed.get("paper", True),
                STATUS_COVER: parsed.get("cover", True),
                STATUS_ERROR: parsed.get("error"),
            }
        except Exception as err:
            _LOGGER.debug("Could not get printer status: %s", err)
            return {
                STATUS_ONLINE: self._device is not None,
                STATUS_PAPER: True,
                STATUS_COVER: True,
                STATUS_ERROR: None,
            }

    def _read_response(self, timeout: float = 1.0) -> bytes:
        """Read response from printer. Override in subclass if supported."""
        return b""


class NetworkPrinter(BasePrinter):
    """Network printer implementation using raw TCP socket."""

    _device: socket.socket | None

    async def connect(self) -> None:
        """Connect to the network printer."""
        host = self.config[CONF_HOST]
        port = int(self.config.get(CONF_PORT, DEFAULT_PORT))

        _LOGGER.debug("Connecting to network printer at %s:%d", host, port)

        try:
            await self.hass.async_add_executor_job(self._connect_sync, host, port)
        except Exception as err:
            raise PrinterConnectionError(
                f"Failed to connect to printer at {host}:{port}: {err}"
            ) from err

    def _connect_sync(self, host: str, port: int) -> None:
        """Synchronous connection implementation."""
        self._device = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._device.settimeout(10)
        self._device.connect((host, port))

        # Send initialization command
        init_cmd = self._profile.cmd_initialize()
        self._send_raw(init_cmd)

    async def disconnect(self) -> None:
        """Disconnect from the printer."""
        if self._device:
            await self.hass.async_add_executor_job(self._disconnect_sync)
            self._device = None

    def _disconnect_sync(self) -> None:
        """Synchronous disconnect implementation."""
        if self._device:
            try:
                self._device.close()
            except Exception as err:
                _LOGGER.warning("Error closing printer connection: %s", err)

    async def is_connected(self) -> bool:
        """Check if printer is connected."""
        return self._device is not None

    def _send_raw(self, data: bytes) -> None:
        """Send raw bytes to the printer."""
        if self._device is None:
            raise PrinterConnectionError("Printer not connected")
        self._device.sendall(data)

    def _read_response(self, timeout: float = 1.0) -> bytes:
        """Read response from printer."""
        if self._device is None:
            return b""
        try:
            self._device.settimeout(timeout)
            return self._device.recv(1024)
        except socket.timeout:
            return b""
        finally:
            self._device.settimeout(10)


class USBPrinter(BasePrinter):
    """USB printer implementation."""

    async def connect(self) -> None:
        """Connect to the USB printer."""
        vendor_id = int(self.config[CONF_VENDOR_ID])
        product_id = int(self.config[CONF_PRODUCT_ID])
        interface = int(self.config.get(CONF_USB_INTERFACE, DEFAULT_USB_INTERFACE))

        _LOGGER.debug(
            "Connecting to USB printer VID:0x%04x PID:0x%04x", vendor_id, product_id
        )

        try:
            await self.hass.async_add_executor_job(
                self._connect_sync, vendor_id, product_id, interface
            )
        except Exception as err:
            raise PrinterConnectionError(
                f"Failed to connect to USB printer: {err}"
            ) from err

    def _connect_sync(self, vendor_id: int, product_id: int, interface: int) -> None:
        """Synchronous connection implementation."""
        import usb.core
        import usb.util

        # Find the device
        device = usb.core.find(idVendor=vendor_id, idProduct=product_id)
        if device is None:
            raise PrinterConnectionError(
                f"USB device not found: VID=0x{vendor_id:04x} PID=0x{product_id:04x}"
            )

        # Detach kernel driver if needed
        try:
            if device.is_kernel_driver_active(interface):
                device.detach_kernel_driver(interface)
        except Exception:
            pass

        # Set configuration
        device.set_configuration()

        # Find the OUT endpoint
        cfg = device.get_active_configuration()
        intf = cfg[(interface, 0)]

        ep_out = usb.util.find_descriptor(
            intf,
            custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress)
            == usb.util.ENDPOINT_OUT,
        )

        if ep_out is None:
            raise PrinterConnectionError("Could not find USB OUT endpoint")

        self._device = device
        self._endpoint = ep_out
        self._interface = interface

        # Send initialization command
        init_cmd = self._profile.cmd_initialize()
        self._send_raw(init_cmd)

    async def disconnect(self) -> None:
        """Disconnect from the printer."""
        if self._device:
            await self.hass.async_add_executor_job(self._disconnect_sync)
            self._device = None

    def _disconnect_sync(self) -> None:
        """Synchronous disconnect implementation."""
        if self._device:
            try:
                import usb.util

                usb.util.dispose_resources(self._device)
            except Exception as err:
                _LOGGER.warning("Error closing USB printer connection: %s", err)

    async def is_connected(self) -> bool:
        """Check if printer is connected."""
        return self._device is not None

    def _send_raw(self, data: bytes) -> None:
        """Send raw bytes to the printer."""
        if self._device is None:
            raise PrinterConnectionError("Printer not connected")
        self._endpoint.write(data)


class BluetoothPrinter(BasePrinter):
    """Bluetooth printer implementation (experimental)."""

    async def connect(self) -> None:
        """Connect to the Bluetooth printer."""
        bt_address = self.config[CONF_BT_ADDRESS]

        _LOGGER.debug("Connecting to Bluetooth printer at %s", bt_address)
        _LOGGER.warning(
            "Bluetooth printer support is experimental and may not work on all platforms"
        )

        try:
            await self.hass.async_add_executor_job(self._connect_sync, bt_address)
        except Exception as err:
            raise PrinterConnectionError(
                f"Failed to connect to Bluetooth printer: {err}"
            ) from err

    def _connect_sync(self, bt_address: str) -> None:
        """Synchronous connection implementation."""
        import serial

        # Bluetooth serial port - this is platform dependent
        # On Linux, you'd need to set up rfcomm first
        self._device = serial.Serial(bt_address, baudrate=9600, timeout=5)

        # Send initialization command
        init_cmd = self._profile.cmd_initialize()
        self._send_raw(init_cmd)

    async def disconnect(self) -> None:
        """Disconnect from the printer."""
        if self._device:
            await self.hass.async_add_executor_job(self._disconnect_sync)
            self._device = None

    def _disconnect_sync(self) -> None:
        """Synchronous disconnect implementation."""
        if self._device:
            try:
                self._device.close()
            except Exception as err:
                _LOGGER.warning("Error closing Bluetooth printer connection: %s", err)

    async def is_connected(self) -> bool:
        """Check if printer is connected."""
        return self._device is not None

    def _send_raw(self, data: bytes) -> None:
        """Send raw bytes to the printer."""
        if self._device is None:
            raise PrinterConnectionError("Printer not connected")
        self._device.write(data)

    def _read_response(self, timeout: float = 1.0) -> bytes:
        """Read response from printer."""
        if self._device is None:
            return b""
        try:
            self._device.timeout = timeout
            return self._device.read(1024)
        except Exception:
            return b""


def create_printer(hass: HomeAssistant, config: dict[str, Any]) -> BasePrinter:
    """Factory function to create the appropriate printer instance."""
    connection_type = config.get(CONF_CONNECTION_TYPE, CONNECTION_TYPE_NETWORK)

    printer_classes = {
        CONNECTION_TYPE_NETWORK: NetworkPrinter,
        CONNECTION_TYPE_USB: USBPrinter,
        CONNECTION_TYPE_BLUETOOTH: BluetoothPrinter,
    }

    printer_class = printer_classes.get(connection_type)
    if printer_class is None:
        raise ValueError(f"Unknown connection type: {connection_type}")

    return printer_class(hass, config)


async def test_connection(hass: HomeAssistant, config: dict[str, Any]) -> dict[str, Any]:
    """Test printer connection and return status."""
    printer = create_printer(hass, config)
    result = {
        "success": False,
        "message": "",
        "status": None,
    }

    try:
        await printer.connect()
        result["success"] = True
        result["message"] = "Successfully connected to printer"
        try:
            result["status"] = await printer.get_status()
        except Exception as err:
            _LOGGER.debug("Could not get printer status: %s", err)
    except PrinterConnectionError as err:
        result["message"] = str(err)
    except Exception as err:
        result["message"] = f"Unexpected error: {err}"
    finally:
        try:
            await printer.disconnect()
        except Exception:
            pass

    return result
