"""Data update coordinator for Receipt Printer integration."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, STATUS_ERROR, STATUS_ONLINE, UPDATE_INTERVAL
from .printer import BasePrinter, PrinterConnectionError

_LOGGER = logging.getLogger(__name__)


class ReceiptPrinterCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator to manage printer status updates."""

    def __init__(
        self,
        hass: HomeAssistant,
        printer: BasePrinter,
        name: str,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=name,
            update_interval=timedelta(seconds=UPDATE_INTERVAL),
        )
        self.printer = printer

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from the printer."""
        try:
            # Check if printer is connected
            is_connected = await self.printer.is_connected()

            if not is_connected:
                # Try to reconnect
                try:
                    await self.printer.connect()
                    is_connected = True
                except PrinterConnectionError:
                    pass

            if is_connected:
                status = await self.printer.get_status()
                return status
            else:
                return {
                    STATUS_ONLINE: False,
                    STATUS_ERROR: "Printer not connected",
                }

        except PrinterConnectionError as err:
            _LOGGER.warning("Error communicating with printer: %s", err)
            return {
                STATUS_ONLINE: False,
                STATUS_ERROR: str(err),
            }
        except Exception as err:
            _LOGGER.error("Unexpected error updating printer status: %s", err)
            raise UpdateFailed(f"Error communicating with printer: {err}") from err

    async def async_shutdown(self) -> None:
        """Disconnect from the printer when shutting down."""
        await self.printer.disconnect()
