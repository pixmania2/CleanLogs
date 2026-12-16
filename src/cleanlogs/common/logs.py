import logging


def configure_logging() -> None:
    """Log to the console. OpenTelemetry adds its own handler when it is enabled."""
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(console)
    root.setLevel(logging.INFO)
    # httpx logs full URLs at INFO, and a Slack webhook URL is a secret.
    logging.getLogger("httpx").setLevel(logging.WARNING)
