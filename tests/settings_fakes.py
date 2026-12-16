from typing import Any

from pydantic_settings import BaseSettings, PydanticBaseSettingsSource

from app.bootstrap.settings import Settings


class IsolatedSettings(Settings):
    """Settings that read only the values they are given: not the environment, not an env file."""

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings,)


def isolated_settings(**values: Any) -> IsolatedSettings:
    return IsolatedSettings(**values)
