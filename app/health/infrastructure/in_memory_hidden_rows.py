"""The hidden rows of the system page in memory, for a test or an app that keeps nothing."""


class InMemoryHiddenRowsRepository:
    def __init__(self) -> None:
        self.keys: list[str] = []

    async def list_hidden_system_rows(self) -> list[str]:
        return list(self.keys)

    async def set_hidden_system_rows(self, keys: list[str]) -> None:
        self.keys = sorted(set(keys))
