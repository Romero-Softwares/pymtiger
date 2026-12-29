"""Assistência interativa com autorização local."""
from .session import Frame, FrameSource, InputBackend, MemorySink, RemoteSession, State, Synthetic, Unavailable
from .transport import RemoteHost, RemoteViewer

__all__ = ["Frame", "FrameSource", "InputBackend", "MemorySink", "RemoteHost",
           "RemoteSession", "RemoteViewer", "State", "Synthetic", "Unavailable"]
