"""Decisões de acesso à câmera sem dependências do Android."""


def camera_action(available, granted, blocked=False):
    """Escolhe a ação para um toque após consultar o estado atual do sistema."""
    if not available:
        return "unavailable"
    if granted:
        return "preview"
    return "settings" if blocked else "request"
