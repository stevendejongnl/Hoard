"""The print states of Klipper that more than one context has a rule about."""

# While a print runs or waits, the printer keeps its power and its movement controls stay locked.
BUSY_PRINT_STATES = ("printing", "paused")
