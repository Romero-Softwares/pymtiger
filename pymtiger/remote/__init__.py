"""Assistência interativa com autorização local."""
from .session import Frame, FrameSource, InputBackend, MemorySink, RemoteSession, State, Synthetic, Unavailable
from .files import FileTransfer
from .transport import RemoteHost, RemoteViewer

from .window import RemoteWindow
from .windows import DesktopInput, Monitor, monitors

__all__ = ["RemoteWindow", "DesktopInput", "Monitor", "monitors", "FileTransfer",
           "Frame", "FrameSource", "InputBackend", "MemorySink", "RemoteHost",
           "RemoteSession", "RemoteViewer", "State", "Synthetic", "Unavailable"]
