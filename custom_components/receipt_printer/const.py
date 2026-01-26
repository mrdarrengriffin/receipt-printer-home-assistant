"""Constants for the Receipt Printer integration."""

from typing import Final

DOMAIN: Final = "receipt_printer"

# Configuration keys
CONF_CONNECTION_TYPE: Final = "connection_type"
CONF_HOST: Final = "host"
CONF_PORT: Final = "port"
CONF_VENDOR_ID: Final = "vendor_id"
CONF_PRODUCT_ID: Final = "product_id"
CONF_USB_INTERFACE: Final = "usb_interface"
CONF_BT_ADDRESS: Final = "bt_address"
CONF_PRINTER_PROFILE: Final = "printer_profile"
CONF_PRINTER_WIDTH: Final = "printer_width"

# Connection types
CONNECTION_TYPE_NETWORK: Final = "network"
CONNECTION_TYPE_USB: Final = "usb"
CONNECTION_TYPE_BLUETOOTH: Final = "bluetooth"

CONNECTION_TYPES: Final = [
    CONNECTION_TYPE_NETWORK,
    CONNECTION_TYPE_USB,
    CONNECTION_TYPE_BLUETOOTH,
]

# Defaults
DEFAULT_PORT: Final = 9100
DEFAULT_PRINTER_WIDTH: Final = 48
DEFAULT_USB_INTERFACE: Final = 0

# Printer profiles (width in characters and command profile)
# "profile" refers to the command profile from profiles/ directory
PRINTER_PROFILES: Final = {
    "generic_58mm": {"name": "Generic ESC/POS (58mm)", "width": 32, "profile": "generic"},
    "generic_80mm": {"name": "Generic ESC/POS (80mm)", "width": 48, "profile": "generic"},
    "starprnt": {"name": "Star StarPRNT", "width": 48, "profile": "starprnt"},
    "custom": {"name": "Custom", "width": None, "profile": "generic"},
}

# Barcode types supported by ESC/POS
BARCODE_TYPES: Final = [
    "UPC-A",
    "UPC-E",
    "EAN13",
    "EAN8",
    "CODE39",
    "ITF",
    "CODABAR",
    "CODE93",
    "CODE128",
]

# Text alignment options
ALIGN_LEFT: Final = "left"
ALIGN_CENTER: Final = "center"
ALIGN_RIGHT: Final = "right"

# Text size options
TEXT_SIZE_NORMAL: Final = "normal"
TEXT_SIZE_DOUBLE_HEIGHT: Final = "double_height"
TEXT_SIZE_DOUBLE_WIDTH: Final = "double_width"
TEXT_SIZE_DOUBLE: Final = "double"

# Services
SERVICE_PRINT: Final = "print"
SERVICE_PRINT_TEMPLATE: Final = "print_template"
SERVICE_PRINT_QR: Final = "print_qr"
SERVICE_PRINT_BARCODE: Final = "print_barcode"
SERVICE_PRINT_IMAGE: Final = "print_image"
SERVICE_CUT: Final = "cut"
SERVICE_FEED: Final = "feed"

# Service attributes
ATTR_TEXT: Final = "text"
ATTR_TEMPLATE: Final = "template"
ATTR_VARIABLES: Final = "variables"
ATTR_DATA: Final = "data"
ATTR_SIZE: Final = "size"
ATTR_BARCODE_TYPE: Final = "barcode_type"
ATTR_IMAGE_PATH: Final = "image_path"
ATTR_IMAGE_URL: Final = "image_url"
ATTR_LINES: Final = "lines"
ATTR_ALIGN: Final = "align"
ATTR_BOLD: Final = "bold"
ATTR_UNDERLINE: Final = "underline"
ATTR_TEXT_SIZE: Final = "text_size"

# Status keys
STATUS_ONLINE: Final = "online"
STATUS_PAPER: Final = "paper"
STATUS_COVER: Final = "cover"
STATUS_ERROR: Final = "error"

# Update interval for status polling (seconds)
UPDATE_INTERVAL: Final = 30
