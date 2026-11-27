import argparse
from pathlib import Path

from procday.bootstrap import MODEL_ENV, build_assistant, build_service, setup_logging
from procday.logging.logging import get_logger
from procday.presentation.console import ConsoleApp


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="ProcDay personal planning console")
    parser.add_argument("--dev", action="store_true", help="use temporary SQLite storage and load sample data")
    parser.add_argument("--db", type=Path, help="SQLite database file (default: ~/.procday/procday.db)")
    parser.add_argument("--model",
                        help=f"LiteLLM model for the assistant, e.g. openai/gpt-5-mini (default: ${MODEL_ENV})")
    args = parser.parse_args(argv)
    if args.dev and args.db is not None:
        parser.error("--db cannot be combined with --dev")

    setup_logging()
    service = build_service(args.db, dev=args.dev, confirmations=True)
    get_logger(__name__).info("Starting ProcDay console")
    ConsoleApp(service, dev_mode=args.dev, assistant=build_assistant(service, args.model)).run()


if __name__ == "__main__":
    main()
