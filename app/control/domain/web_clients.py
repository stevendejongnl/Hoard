"""The web clients of the printer host that Hoard links to."""

from urllib.parse import urlsplit

WEB_CLIENTS = {"fluidd": "Fluidd", "mainsail": "Mainsail"}


def find_installed_clients(config: dict) -> list[str]:
    sections = [name.lower() for name in config if name.startswith("update_manager")]
    return [label for key, label in WEB_CLIENTS.items() if any(key in section for section in sections)]


def describe_web_clients(config: dict, printer_address: str) -> list[dict]:
    """A link to each installed client: they are served on the printer host's own address, without the port."""
    parts = urlsplit(printer_address)
    return [{"name": name, "url": f"{parts.scheme}://{parts.hostname}"} for name in find_installed_clients(config)]
