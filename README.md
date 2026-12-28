# ROV: use your phone as a keyboard for your PC

Scan a QR code, and your phone's browser becomes a touch keyboard for your computer. Made for playing *Hollow Knight* from the couch without wearing out the laptop's keys.

![ROV](assets/banner/rov_banner.png)

- **Nothing to install on the phone.** The PC serves the controller page.
- **Paired.** Each run makes a new code. A client without it can't press anything.
- **No stuck keys.** If the phone locks or loses Wi-Fi mid-press, the key is released.
- **Multi-touch.** Hold a direction and jump at the same time.

## Quick start

You need Python 3.9 or newer, with both devices on the same Wi-Fi.

```bash
git clone https://github.com/IlIGODIlI/Controller.git
cd Controller
pip install -r requirements.txt
python src/server.py
```

Scan the QR code, or open the printed address on your phone. Use `--port` to change the port and `--no-qr` to skip the QR window.

**Nothing happens?** Check that Windows Firewall allows Python on private networks and that VPNs are off. Some games ignore simulated keys or need the server to run as administrator.

## How it works

```mermaid
sequenceDiagram
    participant Phone
    participant Server as server.py
    participant PC as Operating system
    Phone->>Server: Open http://pc:8765/?token=...
    Server-->>Phone: Controller page
    Phone->>Server: WebSocket with the same token
    Server->>Server: Check token and origin
    Phone->>Server: down:w
    Server->>PC: press W
    Phone--xServer: connection lost
    Server->>PC: release W
```

Messages are plain text: `down:<key>`, `up:<key>` and `ping`. Only the keys shown on the page are accepted.

## Security

Traffic isn't encrypted. Someone already able to capture packets on your network could read the code and what you type, so use it on a home network and don't type passwords with it. The code changes every time you restart the server. More in [SECURITY.md](SECURITY.md).

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests start a real server and connect real WebSocket clients, with a fake keyboard in place of yours.

## Licence

GPL-3.0. See [LICENSE](LICENSE).
