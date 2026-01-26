# Receipt Printer Integration for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

A Home Assistant integration for thermal receipt printers supporting multiple brands and connection types.

## Features

- **Multiple Connection Types**: Network (TCP/IP), USB, and Bluetooth (experimental)
- **Multiple Printer Brands**: Epson, Star, Citizen, Bixolon, and generic ESC/POS printers
- **Rich Printing Options**: Text formatting, QR codes, barcodes, and images
- **Template Support**: Use Jinja2 templates for dynamic content
- **Easy Configuration**: UI-based setup wizard

## Supported Printers

Any printer that supports the ESC/POS protocol should work, including:

- Epson TM-T20, TM-T88
- Star TSP100, TSP650
- Citizen CT-S310
- Bixolon SRP-350
- Generic 58mm and 80mm thermal printers

## Installation

### HACS (Recommended)

1. Open HACS in your Home Assistant instance
2. Click on "Integrations"
3. Click the three dots in the top right corner
4. Select "Custom repositories"
5. Add `https://github.com/YOUR_USERNAME/hacs-receipt-printer` with category "Integration"
6. Click "Install"
7. Restart Home Assistant

### Manual Installation

1. Download the `custom_components/receipt_printer` folder from this repository
2. Copy it to your Home Assistant's `custom_components` directory
3. Restart Home Assistant

## Configuration

1. Go to **Settings** > **Devices & Services**
2. Click **Add Integration**
3. Search for "Receipt Printer"
4. Follow the setup wizard:
   - Select connection type (Network/USB/Bluetooth)
   - Enter connection details
   - Select printer profile
   - Test connection

### Network Printer Setup

Enter the IP address and port (default: 9100) of your printer.

### USB Printer Setup

You'll need the Vendor ID and Product ID of your printer:

**Linux:**
```bash
lsusb
# Example output: Bus 001 Device 003: ID 04b8:0202 Seiko Epson Corp.
# Vendor ID: 0x04b8, Product ID: 0x0202
```

**Windows:**
1. Open Device Manager
2. Find your printer under "Universal Serial Bus controllers"
3. Right-click > Properties > Details > Hardware IDs

**Common Vendor IDs:**
| Brand | Vendor ID |
|-------|-----------|
| Epson | 0x04b8 |
| Star | 0x0519 |
| Citizen | 0x1d90 |
| Bixolon | 0x1504 |

### Bluetooth Setup (Experimental)

Enter the Bluetooth MAC address of your printer (e.g., `XX:XX:XX:XX:XX:XX`).

**Note:** Bluetooth support requires additional system configuration and may not work on all platforms.

## Services

### `receipt_printer.print`

Print text with formatting options.

```yaml
service: receipt_printer.print
data:
  text: "Hello, World!"
  align: center
  bold: true
  text_size: double
```

**Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| text | string | required | Text to print |
| align | string | left | Alignment: left, center, right |
| bold | boolean | false | Print in bold |
| underline | boolean | false | Print with underline |
| text_size | string | normal | Size: normal, double_height, double_width, double |

### `receipt_printer.print_template`

Print using a Jinja2 template.

```yaml
service: receipt_printer.print_template
data:
  template: |
    ================================
           ORDER #{{ order_id }}
    ================================
    {% for item in items %}
    {{ item.name.ljust(20) }}${{ item.price }}
    {% endfor %}
    --------------------------------
    TOTAL: ${{ total }}
    ================================
  variables:
    order_id: 12345
    items:
      - name: Coffee
        price: "4.50"
      - name: Muffin
        price: "3.00"
    total: "7.50"
```

### `receipt_printer.print_qr`

Print a QR code.

```yaml
service: receipt_printer.print_qr
data:
  data: "https://www.home-assistant.io"
  size: 8
```

**Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| data | string | required | Data to encode |
| size | int | 8 | QR code size (1-16) |

### `receipt_printer.print_barcode`

Print a barcode.

```yaml
service: receipt_printer.print_barcode
data:
  data: "123456789012"
  barcode_type: EAN13
```

**Parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| data | string | required | Data to encode |
| barcode_type | string | CODE128 | Type: UPC-A, UPC-E, EAN13, EAN8, CODE39, ITF, CODABAR, CODE93, CODE128 |

### `receipt_printer.print_image`

Print an image.

```yaml
service: receipt_printer.print_image
data:
  image_path: "/config/www/logo.png"
  # OR
  image_url: "https://example.com/logo.png"
```

### `receipt_printer.cut`

Cut the paper.

```yaml
service: receipt_printer.cut
data:
  cut_type: full  # or partial
```

### `receipt_printer.feed`

Feed paper.

```yaml
service: receipt_printer.feed
data:
  lines: 5
```

## Example Automations

### Print notification when doorbell rings

```yaml
automation:
  - alias: "Print doorbell notification"
    trigger:
      - platform: state
        entity_id: binary_sensor.doorbell
        to: "on"
    action:
      - service: receipt_printer.print_template
        data:
          template: |
            ================================
                   DOORBELL ALERT
            ================================
            Time: {{ now().strftime('%H:%M:%S') }}
            Date: {{ now().strftime('%Y-%m-%d') }}
            ================================
      - service: receipt_printer.cut
```

### Print daily summary

```yaml
automation:
  - alias: "Print daily summary"
    trigger:
      - platform: time
        at: "08:00:00"
    action:
      - service: receipt_printer.print_template
        data:
          template: |
            ================================
                DAILY SUMMARY
            ================================
            Weather: {{ states('weather.home') }}
            Temp: {{ state_attr('weather.home', 'temperature') }}C

            Calendar Events:
            {% for event in state_attr('calendar.home', 'events')[:5] %}
            - {{ event.summary }}
            {% endfor %}
            ================================
      - service: receipt_printer.cut
```

## Troubleshooting

### Network Printer Not Connecting

1. Verify the printer is powered on and connected to the network
2. Check that port 9100 is not blocked by a firewall
3. Try pinging the printer's IP address
4. Verify the IP address hasn't changed (consider setting a static IP)

### USB Printer Not Working

1. Verify the Vendor ID and Product ID are correct
2. On Linux, ensure proper udev rules are set:
   ```bash
   # /etc/udev/rules.d/99-escpos.rules
   SUBSYSTEM=="usb", ATTR{idVendor}=="04b8", ATTR{idProduct}=="0202", MODE="0666"
   ```
3. Restart udev: `sudo udevadm control --reload-rules`

### Print Quality Issues

1. Check paper roll installation
2. Clean the print head
3. Verify printer profile matches your printer model

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Credits

- Built on top of [python-escpos](https://github.com/python-escpos/python-escpos)
- Inspired by the Home Assistant community
