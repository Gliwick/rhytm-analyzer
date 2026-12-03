"""Denominator choices and validation of preset and custom subdivisions."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class DenominatorField:
    """Combine selected presets with optional comma-separated positive integers."""

    label: str = "Denominators"
    choices: tuple[int, ...] = (2, 3, 4, 6, 8, 12, 16)
    initial: tuple[int, ...] = (12,)

    def validate(self, values: tuple[int, ...]) -> tuple[int, ...]:
        if not values or any(not isinstance(d, int) or isinstance(d, bool) or d <= 0 for d in values):
            raise ValueError("Select at least one positive denominator.")
        return values

    def parse(self, selected: tuple[int, ...], custom: str = "",
              enabled: bool = False) -> tuple[int, ...]:
        values = list(selected)
        if enabled and custom.strip():
            message = "Custom denominators must be positive integers separated by commas."
            for token in custom.split(","):
                token = token.strip()
                if re.fullmatch(r"\+?[0-9]+", token) is None:
                    raise ValueError(message)
                try:
                    value = int(token)
                except ValueError:
                    raise ValueError(message) from None
                if value <= 0:
                    raise ValueError(message)
                values.append(value)
        # Validate before deduplicating, so values such as True cannot hide behind 1.
        return tuple(dict.fromkeys(self.validate(tuple(values))))


DENOMINATORS = DenominatorField()
