"""Entry point: python src/server.py"""
import os
import signal
import sys
import threading

from app import make_server

port = int(os.environ.get("PORT", "5000"))
server = make_server("0.0.0.0", port)


def shutdown(signum, frame):
    print("Signal %s received, shutting down" % signum, flush=True)
    threading.Thread(target=server.shutdown).start()


# Docker sends SIGTERM on "docker stop"; stop cleanly so the container exits quickly.
signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)

print("CampusTrack backend listening on port %d" % port, flush=True)
server.serve_forever()
sys.exit(0)
