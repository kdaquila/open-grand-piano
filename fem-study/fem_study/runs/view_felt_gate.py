import sys
from http.server import ThreadingHTTPServer

import jax

from fem_study.felt_gate.viewer_request_handler import ViewerRequestHandler


def view_felt_gate(port: int) -> None:
    """Serve the felt gate's live viewer on http://127.0.0.1:<port>/ until Ctrl+C.

    The page (felt_gate/felt_gate_viewer.html) reads the drop records in fem-study/results/
    and fem-study/records/, a run's while it is still being written, and redraws as they
    grow. Runs beside the drop, in its own terminal; it only reads.
    Run from fem-study/: uv run python -m fem_study.runs.view_felt_gate [port]
    """
    jax.config.update("jax_enable_x64", True)
    server = ThreadingHTTPServer(("127.0.0.1", port), ViewerRequestHandler)
    print(f"the felt gate's viewer: http://127.0.0.1:{port}/  (Ctrl+C stops it)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    view_felt_gate(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
