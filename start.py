"""Local launcher with an explicit, optional NVIDIA canary."""

import argparse
import getpass
import os
import subprocess
import sys
import warnings
from pathlib import Path


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument(
        "--live",
        action="store_true",
        help="Check NVIDIA with a synthetic incident before serving",
    )
    cli.add_argument("--port", type=int, default=8765)
    args = cli.parse_args()
    os.chdir(Path(__file__).resolve().parent)
    if not Path("web/out/index.html").exists():
        raise SystemExit("Missing console. Run npm ci and npm run check in web first.")
    if args.live:
        from service import intake

        os.environ.update(
            AFTERSHOCK_LIVE="1",
            AFTERSHOCK_BASE_URL=intake._BASE,
            AFTERSHOCK_MODEL=os.getenv("AFTERSHOCK_MODEL", intake._MODEL),
        )
        if not os.getenv("AFTERSHOCK_API_KEY", "").strip():
            if not sys.stdin.isatty():
                raise SystemExit(
                    "Use a local terminal or set AFTERSHOCK_API_KEY on the server."
                )
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)
                    os.environ["AFTERSHOCK_API_KEY"] = getpass.getpass(
                        "Dedicated NVIDIA application key (hidden): "
                    ).strip()
            except (getpass.GetPassWarning, EOFError, KeyboardInterrupt):
                raise SystemExit("Masked key entry unavailable or canceled.") from None
        check = subprocess.run([sys.executable, "-m", "qa.live", "--send"], check=False)
        if check.returncode:
            raise SystemExit(
                "Live verification failed. Start without --live for manual mode."
            )
    else:
        os.environ["AFTERSHOCK_LIVE"] = "0"
    import uvicorn

    print(f"Open http://127.0.0.1:{args.port}/", flush=True)
    uvicorn.run(
        "app:create_app",
        factory=True,
        host="127.0.0.1",
        port=args.port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
