"""The web clients of the printer host that Hoard links to."""

WEB_CLIENTS = {"fluidd": "Fluidd", "mainsail": "Mainsail"}


def find_installed_clients(config: dict) -> list[str]:
    sections = [name.lower() for name in config if name.startswith("update_manager")]
    return [label for key, label in WEB_CLIENTS.items() if any(key in section for section in sections)]
