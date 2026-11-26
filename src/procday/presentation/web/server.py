"""`procday-web`: serve the API, and a built frontend when there is one, on this machine only."""

import argparse
from pathlib import Path

import uvicorn

from procday.bootstrap import build_service, setup_logging
from procday.logging.logging import get_logger
from procday.presentation.web.api.app import create_app

FRONTENDS_DIR = Path(__file__).parent / "frontends"
DEFAULT_FRONTEND = "default"


def frontend_dir(choice: str) -> Path:
    """The folder to serve for `--frontend`: a name in web/frontends/ means its dist/ build; a path is used
    as given, or its dist/ if it has one."""
    path = Path(choice).expanduser()
    if path.is_dir():
        return path / "dist" if (path / "dist").is_dir() else path
    return FRONTENDS_DIR / choice / "dist"


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="ProcDay web app")
    parser.add_argument("--dev", action="store_true", help="use temporary SQLite storage and load sample data")
    parser.add_argument("--db", type=Path, help="SQLite database file (default: ~/.procday/procday.db)")
    parser.add_argument("--frontend", default=DEFAULT_FRONTEND,
                        help=f"a frontend name in web/frontends/ or a path to a build (default: {DEFAULT_FRONTEND})")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if args.dev and args.db is not None:
        parser.error("--db cannot be combined with --dev")

    setup_logging()
    logger = get_logger(__name__)
    ui = frontend_dir(args.frontend)
    if not (ui / "index.html").is_file():
        print(f"No built frontend at {ui}; serving the API only (see /docs).")
    app = create_app(build_service(args.db, dev=args.dev), frontend_dir=ui)
    logger.info(f"Starting ProcDay web on port {args.port}, frontend {ui}")
    # Single-user app: listen on localhost only.
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
