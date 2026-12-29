"""Demonstração sem monitor, rede ou dados reais."""
from pymtiger.remote import MemorySink, RemoteSession, Synthetic


class Pad:
    def __init__(self):
        self.text = ""

    def insert(self, text):
        self.text = (self.text + text)[-2048:]

    def release(self):
        pass  # Inserção atômica, sem teclas mantidas.


def main():
    pad = Pad()
    session = RemoteSession(Synthetic(), pad)
    sink = MemorySink()
    session.request("simulação")
    assert session.snapshot() is None
    session.approve()
    sink.show(1, session.snapshot())
    session.request_control(session.epoch)
    session.decide_control(True)
    epoch = session.epoch
    session.insert(epoch, "Ação")
    session.revoke()
    assert not session.insert(epoch, "atrasada")
    assert pad.text == "Ação"
    sink.show(2, session.snapshot())
    session.pause()
    sink.clear()
    session.resume()
    session.close()
    print("Simulação concluída. Quadros recebidos", sink.sequence)


if __name__ == "__main__":
    main()
