"""What can go wrong with a command to the printer, named for what happened."""


class PrinterFailedError(Exception):
    """The printer could not answer or refused. `text` explains the cause to the person who asked."""

    def __init__(self, status_code: int, text: str) -> None:
        super().__init__(text)
        self.status_code = status_code
        self.text = text


class PrinterLockedError(Exception):
    """The printer is printing or paused, so it does not move or run code now."""


class NothingToSaveError(Exception):
    """No change waits for a SAVE_CONFIG."""


class CalibrationStepNotFoundError(Exception):
    """The step is not one of the calibration steps."""


class LogNotFoundError(Exception):
    """The name is not one of the logs that Hoard offers."""


class PrinterObjectMissingError(Exception):
    """The printer did not report an object that the answer needs."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.name = name
