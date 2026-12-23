from .base import Driver, Executor, Observation, Observer
from .mock import MockDriver

__all__ = ["Driver", "Executor", "Observation", "Observer", "MockDriver", "create_driver"]


def create_driver(platform: str | None = None, enable_input: bool = False):
    import sys

    selected = (platform or sys.platform).lower()
    if selected == "mock":
        return MockDriver()
    if selected == "darwin":
        from .macos import MacOSDriver

        return MacOSDriver(enable_input=enable_input)
    if selected == "win32":
        from .windows import WindowsDriver

        return WindowsDriver(enable_input=enable_input)
    raise ValueError(f"unsupported driver platform: {selected}")
