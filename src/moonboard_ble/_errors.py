"""Exceptions raised by the library."""


class MoonBoardError(Exception):
    """Base class of every exception raised by this library."""


class ProtocolError(MoonBoardError, ValueError):
    """A hold, flag or frame is not valid in the MoonBoard protocol."""


class BoardNotFoundError(MoonBoardError):
    """No MoonBoard controller was found."""


class UnsupportedControllerError(MoonBoardError):
    """The device does not offer a protocol that this library speaks."""


class BoardConnectionError(MoonBoardError):
    """The connection could not be made, was lost, or is not open."""
