"""`procday-web`: serve the API, and a built frontend when there is one, on this machine only."""

import argparse
from pathlib import Path

import uvicorn

from procday.bootstrap import MODEL_ENV, build_assistant, build_service, setup_logging
from procday.logging.logging import get_logger
from procday.presentation.web.api.app import create_app

FRONTENDS_DIR = Path(__file__).parent / "frontends"
DEFAULT_FRONTEND = "default"


def frontend_dir(choice: str) -> Path:
    """The folder to serve for `--frontend`: a path, or else a name in web/frontends/. A frontend with a
    build step (a package.json or a dist/) is served from its dist/; one without is served as it is."""
    path = Path(choice).expanduser()
    folder = path if path.is_dir() else FRONTENDS_DIR / choice
    built = (folder / "dist").is_dir() or (folder / "package.json").is_file()
    return folder / "dist" if built else folder


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="ProcDay web app")
    parser.add_argument("--dev", action="store_true", help="use temporary SQLite storage and load sample data")
    parser.add_argument("--db", type=Path, help="SQLite database file (default: ~/.procday/procday.db)")
    parser.add_argument("--frontend", default=DEFAULT_FRONTEND,
                        help=f"a frontend name in web/frontends/ or a path to a build (default: {DEFAULT_FRONTEND})")
    parser.add_argument("--model",
                        help=f"LiteLLM model for the assistant, e.g. openai/gpt-5-mini (default: ${MODEL_ENV})")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if args.dev and args.db is not None:
        parser.error("--db cannot be combined with --dev")

    setup_logging()
    logger = get_logger(__name__)
    ui = frontend_dir(args.frontend)
    if not (ui / "index.html").is_file():
        print(f"No built frontend at {ui}; serving the API only (see /docs).")
    # Sensitive calls wait for the user's yes (Confirm 01); the frontend asks the service's question.
    service = build_service(args.db, dev=args.dev, confirmations=True)
    app = create_app(service, frontend_dir=ui, assistant=build_assistant(service, args.model))
    logger.info(f"Starting ProcDay web on port {args.port}, frontend {ui}")
    # Single-user app: listen on localhost only.
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
