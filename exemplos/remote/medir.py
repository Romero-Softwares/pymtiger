"""Mede ciclos com processos lógicos em threads, TLS real e imagem sintética."""
from pathlib import Path
from statistics import mean, quantiles
from tempfile import TemporaryDirectory
from threading import Thread, active_count
from time import monotonic, process_time, sleep
import tracemalloc

from pymtiger.remote import RemoteHost, RemoteViewer, RemoteSession, State, Synthetic
from .certificados import issue


def wait(condition):
    deadline = monotonic() + 6
    while not condition():
        if monotonic() >= deadline:
            raise TimeoutError("Sem progresso")
        sleep(.002)


def cycle(path, fingerprint):
    session = RemoteSession(Synthetic(1280, 720))
    host = RemoteHost(session, fingerprint, path/"ca.pem", path/"host.pem", path/"host.key", port=0)
    workers = []
    errors = []

    def launch(endpoint, *args):
        def run():
            try:
                endpoint.run(*args)
            except OSError as error:
                if not host.stop.is_set() and session.state != State.END:
                    errors.append(error)

        worker = Thread(target=run)
        workers.append(worker)
        worker.start()

    viewer = None
    try:
        launch(host)
        wait(host.ready.is_set)
        viewer = RemoteViewer(path/"ca.pem", path/"viewer.pem", path/"viewer.key", port=host.port)
        launch(viewer, host.invite.secret)
        wait(lambda: session.state == State.WAIT)
        start = monotonic()
        session.approve()
        wait(lambda: viewer.sink.frame is not None)
        first = monotonic()
        sequence = viewer.sink.sequence
        wait(lambda: viewer.sink.sequence >= sequence + 4)
        fps = (viewer.sink.sequence-sequence)/(monotonic()-first)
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
