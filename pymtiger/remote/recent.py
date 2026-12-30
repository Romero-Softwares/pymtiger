"""Histórico por nome. Os códigos de oferta são temporários."""


class RecentDevices:
    limit = 3

    def __init__(self, names=()):
        self.names = list(dict.fromkeys(names))[:self.limit]
        self.available = None

    def remember(self, name):
        self.names = [name] + [n for n in self.names if n != name][:self.limit - 1]

    def update(self, devices, selected=None):
        self.available = list(devices.values())
        order = {name: i for i, name in enumerate(self.names)}
        items = sorted(devices.items(), key=lambda item: order.get(item[1], self.limit))
        if selected in items:
            index = items.index(selected)
            return items[index:] + items[:index]
        return items

    def line(self, index):
        if index >= len(self.names):
            return "Nenhuma conexão recente" if index == 0 else ""
        name = self.names[index]
        if self.available is None:
            status = "Sem confirmação"
        else:
            count = self.available.count(name)
            status = f"Online ({count} PCs)" if count > 1 else "Online" if count else "Offline"
        return f"{status}  •  {name}"
