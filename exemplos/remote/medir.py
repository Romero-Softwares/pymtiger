"""Mede ciclos com processos lógicos em threads, TLS real e imagem sintética."""
from pathlib import Path
from statistics import mean, quantiles
from tempfile import TemporaryDirectory
from threading import Thread, active_count
from time import monotonic, process_time, sleep
import tracemalloc

from pymtiger.remote import MemorySink, RemoteHost, RemoteViewer, RemoteSession, State, Synthetic
from .certificados import issue


def wait(condition, timeout=6):
    deadline = monotonic() + timeout
    while not condition():
        if monotonic() >= deadline:
            raise TimeoutError("Sem progresso")
        sleep(.002)


class TimedSink(MemorySink):
    def __init__(self, samples):
        super().__init__()
        if samples < 2:
            raise ValueError("Informe pelo menos dois quadros")
        self.samples = samples
        self.times = []

    def show(self, sequence, frame):
        super().show(sequence, frame)
        if len(self.times) < self.samples:
            self.times.append(monotonic())

    def fps(self):
        return (len(self.times) - 1) / (self.times[-1] - self.times[0])


def cycle(path, fingerprint, samples=5):
    sink = TimedSink(samples)
    session = RemoteSession(Synthetic(1280, 720))
    host = RemoteHost(session, fingerprint, path/"ca.pem", path/"host.pem", path/"host.key", port=0)
    workers = []
    errors = []

    def wait_for(condition, timeout=6):
        wait(lambda: errors or condition(), timeout)
        if errors:
            raise errors[0]

    def launch(endpoint, *args):
        def run():
            try:
                endpoint.run(*args)
            except OSError as error:
                if endpoint is host or not host.stop.is_set():
                    errors.append(error)
            except Exception as error:
                errors.append(error)

        worker = Thread(target=run)
        workers.append(worker)
        worker.start()
        return worker

    viewer = None
    try:
        server = launch(host)
        wait_for(host.ready.is_set)
        viewer = RemoteViewer(path/"ca.pem", path/"viewer.pem", path/"viewer.key", port=host.port, sink=sink)
        launch(viewer, host.invite.secret)
        wait_for(lambda: session.state == State.WAIT)
        start = monotonic()
        session.approve()
        wait_for(lambda: len(sink.times) == samples, timeout=6 + samples * 0.1)
        first = sink.times[0]
        fps = sink.fps()
        # show() precede a resposta do viewer. Termine a troca antes do shutdown.
        host.stop.set()
        server.join(6)
        if server.is_alive():
            raise TimeoutError("Host não concluiu a última troca")
    finally:
        host.close()
        if viewer:
            viewer.close()
        for worker in workers:
            worker.join(6)
            if worker.is_alive():
                raise TimeoutError("Thread ainda ativa")
    if errors:
        raise errors[0]
    return 1000*(first-start), fps


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "tls"
        fingerprint = issue(path, "127.0.0.1")
        threads = active_count()
        tracemalloc.start()
        start, cpu = monotonic(), process_time()
        results = [cycle(path, fingerprint) for _ in range(20)]
        elapsed = monotonic() - start
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        latency, fps = zip(*results)
        print(f"20 ciclos TLS em {elapsed:.2f}s, CPU {process_time()-cpu:.2f}s, "
              f"pico Python {peak/2**20:.2f} MiB, delta threads {active_count()-threads}")
        print(f"Recepção média {mean(fps):.2f} FPS, p95 aprovação ao primeiro quadro "
              f"{quantiles(latency, n=20, method='inclusive')[-1]:.1f} ms")
