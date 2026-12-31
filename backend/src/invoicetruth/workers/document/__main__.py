from __future__ import annotations

from invoicetruth.core.config import get_settings, reset_settings_cache
from invoicetruth.core.logging import configure_logging
from invoicetruth.db.session import configure_session
from invoicetruth.jobs.handlers import register_truthocr_handlers
from invoicetruth.jobs.worker import run_worker
from invoicetruth.truthocr.providers.registry import initialize_provider_registry


def main() -> None:
    reset_settings_cache()
    settings = get_settings()
    configure_logging(
        "document-worker",
        settings.service_version,
        settings.environment.value,
        settings.log_level,
    )
    configure_session(settings)
    register_truthocr_handlers()
    initialize_provider_registry()
    run_worker(settings)


if __name__ == "__main__":
    main()
