from io import StringIO

from celery import shared_task
from django.core.management import call_command

# Only these commands may run from the queue
ALLOWED_COMMANDS = {
    "manual_inspire",
}


@shared_task(time_limit=60 * 60)  # 1h limit; overrides the global 30 min
def run_management_command(name, *args, **kwargs):
    if name not in ALLOWED_COMMANDS:
        raise ValueError(f"Command {name!r} is not allowed on the queue")
    out = StringIO()
    call_command(name, *args, stdout=out, stderr=out, **kwargs)
    return out.getvalue()  # captured output shows up in Flower / the result backend
