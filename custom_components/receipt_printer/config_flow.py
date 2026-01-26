"""Config flow for Receipt Printer integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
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
    CONNECTION_TYPES,
    DEFAULT_PORT,
    DEFAULT_PRINTER_WIDTH,
    DEFAULT_USB_INTERFACE,
    DOMAIN,
    PRINTER_PROFILES,
)
from .printer import test_connection

_LOGGER = logging.getLogger(__name__)


class ReceiptPrinterConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Receipt Printer."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._config: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Get the options flow for this handler."""
        return ReceiptPrinterOptionsFlow(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step - select connection type."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._config[CONF_CONNECTION_TYPE] = user_input[CONF_CONNECTION_TYPE]

            if user_input[CONF_CONNECTION_TYPE] == CONNECTION_TYPE_NETWORK:
                return await self.async_step_network()
            elif user_input[CONF_CONNECTION_TYPE] == CONNECTION_TYPE_USB:
                return await self.async_step_usb()
            elif user_input[CONF_CONNECTION_TYPE] == CONNECTION_TYPE_BLUETOOTH:
                return await self.async_step_bluetooth()

        connection_options = [
            {"value": CONNECTION_TYPE_NETWORK, "label": "Network (TCP/IP)"},
            {"value": CONNECTION_TYPE_USB, "label": "USB"},
            {"value": CONNECTION_TYPE_BLUETOOTH, "label": "Bluetooth (Experimental)"},
        ]

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CONNECTION_TYPE): SelectSelector(
                        SelectSelectorConfig(
                            options=connection_options,
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_network(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle network connection configuration."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._config[CONF_HOST] = user_input[CONF_HOST]
            self._config[CONF_PORT] = int(user_input.get(CONF_PORT, DEFAULT_PORT))

            return await self.async_step_profile()

        return self.async_show_form(
            step_id="network",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.TEXT)
                    ),
                    vol.Optional(CONF_PORT, default=DEFAULT_PORT): NumberSelector(
                        NumberSelectorConfig(
                            min=1,
                            max=65535,
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_usb(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle USB connection configuration."""
        errors: dict[str, str] = {}

        if user_input is not None:
            # Parse hex values if provided as strings
            vendor_id = user_input[CONF_VENDOR_ID]
            product_id = user_input[CONF_PRODUCT_ID]

            if isinstance(vendor_id, str):
                vendor_id = int(vendor_id, 16) if vendor_id.startswith("0x") else int(vendor_id)
            if isinstance(product_id, str):
                product_id = int(product_id, 16) if product_id.startswith("0x") else int(product_id)

            self._config[CONF_VENDOR_ID] = vendor_id
            self._config[CONF_PRODUCT_ID] = product_id
            self._config[CONF_USB_INTERFACE] = int(user_input.get(
                CONF_USB_INTERFACE, DEFAULT_USB_INTERFACE
            ))

            return await self.async_step_profile()

        return self.async_show_form(
            step_id="usb",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_VENDOR_ID): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.TEXT)
                    ),
                    vol.Required(CONF_PRODUCT_ID): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.TEXT)
                    ),
                    vol.Optional(
                        CONF_USB_INTERFACE, default=DEFAULT_USB_INTERFACE
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=0,
                            max=10,
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                }
            ),
            errors=errors,
            description_placeholders={
                "vendor_example": "0x04b8 (Epson)",
                "product_example": "0x0202 (TM-T20II)",
            },
        )

    async def async_step_bluetooth(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle Bluetooth connection configuration."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._config[CONF_BT_ADDRESS] = user_input[CONF_BT_ADDRESS]

            return await self.async_step_profile()

        return self.async_show_form(
            step_id="bluetooth",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_BT_ADDRESS): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.TEXT)
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_profile(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle printer profile selection."""
        errors: dict[str, str] = {}

        if user_input is not None:
            profile_key = user_input[CONF_PRINTER_PROFILE]
            profile_data = PRINTER_PROFILES[profile_key]

            # Store the command profile (generic, star, etc.)
            self._config[CONF_PRINTER_PROFILE] = profile_data["profile"]

            if profile_key == "custom":
                self._config[CONF_PRINTER_WIDTH] = int(user_input.get(
                    CONF_PRINTER_WIDTH, DEFAULT_PRINTER_WIDTH
                ))
            else:
                self._config[CONF_PRINTER_WIDTH] = profile_data["width"]

            return await self.async_step_test()

        profile_options = [
            {"value": key, "label": value["name"]}
            for key, value in PRINTER_PROFILES.items()
        ]

        return self.async_show_form(
            step_id="profile",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_PRINTER_PROFILE, default="generic_58mm"
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=profile_options,
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Optional(
                        CONF_PRINTER_WIDTH, default=DEFAULT_PRINTER_WIDTH
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=16,
                            max=80,
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_test(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Test the printer connection."""
        errors: dict[str, str] = {}

        if user_input is not None:
            if user_input.get("test_connection", True):
                # Test the connection
                result = await test_connection(self.hass, self._config)

                if not result["success"]:
                    errors["base"] = "cannot_connect"
                    return self.async_show_form(
                        step_id="test",
                        data_schema=vol.Schema(
                            {
                                vol.Optional("test_connection", default=True): bool,
                            }
                        ),
                        errors=errors,
                        description_placeholders={
                            "error_message": result["message"],
                        },
                    )

            # Generate a unique title
            connection_type = self._config[CONF_CONNECTION_TYPE]
            if connection_type == CONNECTION_TYPE_NETWORK:
                title = f"Receipt Printer ({self._config[CONF_HOST]})"
            elif connection_type == CONNECTION_TYPE_USB:
                title = f"Receipt Printer (USB)"
            else:
                title = f"Receipt Printer (Bluetooth)"

            # Check for existing entries with same configuration
            await self.async_set_unique_id(self._generate_unique_id())
            self._abort_if_unique_id_configured()

            return self.async_create_entry(title=title, data=self._config)

        return self.async_show_form(
            step_id="test",
            data_schema=vol.Schema(
                {
                    vol.Optional("test_connection", default=True): bool,
                }
            ),
            errors=errors,
        )

    def _generate_unique_id(self) -> str:
        """Generate a unique ID based on configuration."""
        connection_type = self._config[CONF_CONNECTION_TYPE]

        if connection_type == CONNECTION_TYPE_NETWORK:
            return f"network_{self._config[CONF_HOST]}_{self._config.get(CONF_PORT, DEFAULT_PORT)}"
        elif connection_type == CONNECTION_TYPE_USB:
            return f"usb_{self._config[CONF_VENDOR_ID]}_{self._config[CONF_PRODUCT_ID]}"
        elif connection_type == CONNECTION_TYPE_BLUETOOTH:
            return f"bluetooth_{self._config[CONF_BT_ADDRESS]}"

        return f"printer_{id(self)}"


class ReceiptPrinterOptionsFlow(OptionsFlow):
    """Handle options flow for Receipt Printer."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle options flow."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        # Command profile options (from profiles/ directory)
        from .profiles import get_available_profiles

        command_profile_options = [
            {"value": p["id"], "label": p["name"]}
            for p in get_available_profiles()
        ]

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_PRINTER_PROFILE,
                        default=self.config_entry.data.get(
                            CONF_PRINTER_PROFILE, "generic"
                        ),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=command_profile_options,
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Optional(
                        CONF_PRINTER_WIDTH,
                        default=self.config_entry.data.get(
                            CONF_PRINTER_WIDTH, DEFAULT_PRINTER_WIDTH
                        ),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=16,
                            max=80,
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                }
            ),
        )
