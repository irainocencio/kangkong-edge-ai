
"""
Application entry point.

Starts the Kangkong Edge AI Monitoring System
in command-line or dashboard mode.
"""

import argparse

from app.config.settings import settings
from app.core.bootstrap import Bootstrap
from app.web import create_app


def parse_arguments():
    """Parse application startup options."""
    parser = argparse.ArgumentParser(
        description="Kangkong Edge AI Monitoring System"
    )

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--continuous",
        action="store_true",
        help=(
            "run monitoring repeatedly using the configured "
            "monitoring interval"
        ),
    )

    mode.add_argument(
        "--dashboard",
        action="store_true",
        help="start the web dashboard and its monitoring API",
    )

    return parser.parse_args()


def run_dashboard(application):
    """Start Flask using the already-built application instance."""

    application.lifecycle.startup()

    try:
        web_app = create_app(application)

        web_app.run(
            host=settings.dashboard.host,
            port=settings.dashboard.port,
            debug=False,
            use_reloader=False,
            threaded=True,
        )

    except KeyboardInterrupt:
        pass

    finally:
        application.shutdown()


def main():
    """Build and execute the application."""

    args = parse_arguments()

    application = Bootstrap().build()

    if args.dashboard:
        run_dashboard(application)
    else:
        application.run(continuous=args.continuous)


if __name__ == "__main__":
    main()
