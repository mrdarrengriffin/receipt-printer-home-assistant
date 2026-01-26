"""Receipt Printer integration for Home Assistant."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.template import Template

from .const import (
    ALIGN_CENTER,
    ALIGN_LEFT,
    ATTR_ALIGN,
    ATTR_BARCODE_TYPE,
    ATTR_BOLD,
    ATTR_DATA,
    ATTR_IMAGE_PATH,
    ATTR_IMAGE_URL,
    ATTR_LINES,
    ATTR_SIZE,
    ATTR_TEMPLATE,
    ATTR_TEXT,
    ATTR_TEXT_SIZE,
    ATTR_UNDERLINE,
    ATTR_VARIABLES,
    BARCODE_TYPES,
    DOMAIN,
    SERVICE_CUT,
    SERVICE_FEED,
    SERVICE_PRINT,
    SERVICE_PRINT_BARCODE,
    SERVICE_PRINT_IMAGE,
    SERVICE_PRINT_QR,
    SERVICE_PRINT_TEMPLATE,
    TEXT_SIZE_DOUBLE,
    TEXT_SIZE_DOUBLE_HEIGHT,
    TEXT_SIZE_DOUBLE_WIDTH,
    TEXT_SIZE_NORMAL,
)
from .coordinator import ReceiptPrinterCoordinator
from .printer import create_printer, PrinterConnectionError

_LOGGER = logging.getLogger(__name__)

type ReceiptPrinterConfigEntry = ConfigEntry[ReceiptPrinterCoordinator]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the Receipt Printer component."""
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ReceiptPrinterConfigEntry) -> bool:
    """Set up Receipt Printer from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    # Create printer instance
    printer = create_printer(hass, dict(entry.data))

    # Connect to printer
    try:
        await printer.connect()
    except PrinterConnectionError as err:
        _LOGGER.error("Failed to connect to printer: %s", err)
        # Don't fail setup, coordinator will retry
        pass

    # Create coordinator
    coordinator = ReceiptPrinterCoordinator(
        hass,
        printer,
        f"{DOMAIN}_{entry.entry_id}",
    )

    # Store coordinator
    entry.runtime_data = coordinator
    hass.data[DOMAIN][entry.entry_id] = coordinator

    # Register device
    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Receipt Printer",
        model=entry.data.get("printer_profile", "Generic"),
    )

    # Start coordinator
    await coordinator.async_config_entry_first_refresh()

    # Register services if not already registered
    if not hass.services.has_service(DOMAIN, SERVICE_PRINT):
        await _async_register_services(hass)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ReceiptPrinterConfigEntry) -> bool:
    """Unload a config entry."""
    coordinator: ReceiptPrinterCoordinator = entry.runtime_data

    # Disconnect printer
    await coordinator.async_shutdown()

    # Remove from data store
    hass.data[DOMAIN].pop(entry.entry_id, None)

    # Unregister services if no more entries
    if not hass.data[DOMAIN]:
        for service in [
            SERVICE_PRINT,
            SERVICE_PRINT_TEMPLATE,
            SERVICE_PRINT_QR,
            SERVICE_PRINT_BARCODE,
            SERVICE_PRINT_IMAGE,
            SERVICE_CUT,
            SERVICE_FEED,
        ]:
            hass.services.async_remove(DOMAIN, service)

    return True


async def _async_register_services(hass: HomeAssistant) -> None:
    """Register all services for the integration."""

    async def _get_coordinator(call: ServiceCall) -> ReceiptPrinterCoordinator:
        """Get the coordinator from service call."""
        device_id = call.data.get(CONF_DEVICE_ID)

        if device_id:
            # Find coordinator by device ID
            device_registry = dr.async_get(hass)
            device = device_registry.async_get(device_id)
            if device:
                for identifier in device.identifiers:
                    if identifier[0] == DOMAIN:
                        entry_id = identifier[1]
                        if entry_id in hass.data[DOMAIN]:
                            return hass.data[DOMAIN][entry_id]

        # If no device specified or not found, use first available
        if hass.data[DOMAIN]:
            return next(iter(hass.data[DOMAIN].values()))

        raise ValueError("No receipt printer configured")

    async def handle_print(call: ServiceCall) -> None:
        """Handle the print service call."""
        coordinator = await _get_coordinator(call)
        text = call.data[ATTR_TEXT]
        align = call.data.get(ATTR_ALIGN, ALIGN_LEFT)
        bold = call.data.get(ATTR_BOLD, False)
        underline = call.data.get(ATTR_UNDERLINE, False)
        text_size = call.data.get(ATTR_TEXT_SIZE, TEXT_SIZE_NORMAL)

        await coordinator.printer.print_text(
            text,
            align=align,
            bold=bold,
            underline=underline,
            text_size=text_size,
        )

    async def handle_print_template(call: ServiceCall) -> None:
        """Handle the print_template service call."""
        coordinator = await _get_coordinator(call)
        template_str = call.data[ATTR_TEMPLATE]
        variables = call.data.get(ATTR_VARIABLES, {})

        # Render template
        template = Template(template_str, hass)
        rendered = template.async_render(variables)

        await coordinator.printer.print_text(str(rendered))

    async def handle_print_qr(call: ServiceCall) -> None:
        """Handle the print_qr service call."""
        coordinator = await _get_coordinator(call)
        data = call.data[ATTR_DATA]
        size = int(call.data.get(ATTR_SIZE, 8))

        await coordinator.printer.print_qr(data, size=size)

    async def handle_print_barcode(call: ServiceCall) -> None:
        """Handle the print_barcode service call."""
        coordinator = await _get_coordinator(call)
        data = call.data[ATTR_DATA]
        barcode_type = call.data.get(ATTR_BARCODE_TYPE, "CODE128")

        await coordinator.printer.print_barcode(data, barcode_type=barcode_type)

    async def handle_print_image(call: ServiceCall) -> None:
        """Handle the print_image service call."""
        coordinator = await _get_coordinator(call)
        image_path = call.data.get(ATTR_IMAGE_PATH)
        image_url = call.data.get(ATTR_IMAGE_URL)

        if image_url:
            # Download image from URL
            import aiohttp
            import tempfile
            import os

            async with aiohttp.ClientSession() as session:
                async with session.get(image_url) as response:
                    if response.status == 200:
                        content = await response.read()
                        # Save to temp file
                        fd, temp_path = tempfile.mkstemp(suffix=".png")
                        try:
                            os.write(fd, content)
                            os.close(fd)
                            await coordinator.printer.print_image(temp_path)
                        finally:
                            os.unlink(temp_path)
                    else:
                        raise ValueError(f"Failed to download image: HTTP {response.status}")
        elif image_path:
            await coordinator.printer.print_image(image_path)
        else:
            raise ValueError("Either image_path or image_url must be provided")

    async def handle_cut(call: ServiceCall) -> None:
        """Handle the cut service call."""
        coordinator = await _get_coordinator(call)
        await coordinator.printer.cut()

    async def handle_feed(call: ServiceCall) -> None:
        """Handle the feed service call."""
        coordinator = await _get_coordinator(call)
        lines = int(call.data.get(ATTR_LINES, 3))

        await coordinator.printer.feed(lines=lines)

    # Service schemas
    print_schema = vol.Schema(
        {
            vol.Optional(CONF_DEVICE_ID): cv.string,
            vol.Required(ATTR_TEXT): cv.string,
            vol.Optional(ATTR_ALIGN, default=ALIGN_LEFT): vol.In(
                [ALIGN_LEFT, ALIGN_CENTER, "right"]
            ),
            vol.Optional(ATTR_BOLD, default=False): cv.boolean,
            vol.Optional(ATTR_UNDERLINE, default=False): cv.boolean,
            vol.Optional(ATTR_TEXT_SIZE, default=TEXT_SIZE_NORMAL): vol.In(
                [TEXT_SIZE_NORMAL, TEXT_SIZE_DOUBLE_HEIGHT, TEXT_SIZE_DOUBLE_WIDTH, TEXT_SIZE_DOUBLE]
            ),
        }
    )

    print_template_schema = vol.Schema(
        {
            vol.Optional(CONF_DEVICE_ID): cv.string,
            vol.Required(ATTR_TEMPLATE): cv.string,
            vol.Optional(ATTR_VARIABLES, default={}): dict,
        }
    )

    print_qr_schema = vol.Schema(
        {
            vol.Optional(CONF_DEVICE_ID): cv.string,
            vol.Required(ATTR_DATA): cv.string,
            vol.Optional(ATTR_SIZE, default=8): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=16)
            ),
        }
    )

    print_barcode_schema = vol.Schema(
        {
            vol.Optional(CONF_DEVICE_ID): cv.string,
            vol.Required(ATTR_DATA): cv.string,
            vol.Optional(ATTR_BARCODE_TYPE, default="CODE128"): vol.In(BARCODE_TYPES),
        }
    )

    print_image_schema = vol.Schema(
        {
            vol.Optional(CONF_DEVICE_ID): cv.string,
            vol.Optional(ATTR_IMAGE_PATH): cv.string,
            vol.Optional(ATTR_IMAGE_URL): cv.url,
        }
    )

    cut_schema = vol.Schema(
        {
            vol.Optional(CONF_DEVICE_ID): cv.string,
        }
    )

    feed_schema = vol.Schema(
        {
            vol.Optional(CONF_DEVICE_ID): cv.string,
            vol.Optional(ATTR_LINES, default=3): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=20)
            ),
        }
    )

    # Register services
    hass.services.async_register(DOMAIN, SERVICE_PRINT, handle_print, schema=print_schema)
    hass.services.async_register(
        DOMAIN, SERVICE_PRINT_TEMPLATE, handle_print_template, schema=print_template_schema
    )
    hass.services.async_register(DOMAIN, SERVICE_PRINT_QR, handle_print_qr, schema=print_qr_schema)
    hass.services.async_register(
        DOMAIN, SERVICE_PRINT_BARCODE, handle_print_barcode, schema=print_barcode_schema
    )
    hass.services.async_register(
        DOMAIN, SERVICE_PRINT_IMAGE, handle_print_image, schema=print_image_schema
    )
    hass.services.async_register(DOMAIN, SERVICE_CUT, handle_cut, schema=cut_schema)
    hass.services.async_register(DOMAIN, SERVICE_FEED, handle_feed, schema=feed_schema)
