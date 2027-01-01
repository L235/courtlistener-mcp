"""JSON logs in the shape Railway reads. One file, standard library only: copy it into a service.

The same file is copied into each service that uses it; change the shared copy first, then copy it
out again, so the services stay alike.

Each log line is one JSON object on stdout:

    {"level": "info", "message": "Saved thread", "logger": "worker", "event": "save_done", "count": 3}

Railway uses `level` (debug, info, warn, error) for the colour and the level filter, shows `message`
as the text, and makes every other key a filter: `@event:save_done`, `@level:error`. Writing to
stdout matters: Railway marks every plain stderr line as an error.

Use:

    import logging, jsonlog
    jsonlog.setup(secrets=[os.environ.get("MCP_SECRET")])
    log = logging.getLogger("myservice")
    jsonlog.startup(log, version="1.2")
    log.info("Saved thread", extra={"event": "save_done", "count": 3})
    try: ...
    except Exception: log.exception("Save failed", extra={"event": "save_failed"})

Rules for what to log: identifiers, counts, durations, outcomes, error types and API error codes.
Never message text, personal data, tokens or secret URLs. Strings passed in `secrets` are replaced
with "[redacted]" in every line, as a safety net, not as a licence.
"""
import json
import logging
import os
import sys
import threading
import traceback

LEVELS = {"DEBUG": "debug", "INFO": "info", "WARNING": "warn", "ERROR": "error", "CRITICAL": "error"}
# Record attributes that are not worth a field. color_message is uvicorn's copy with terminal colours.
_STANDARD = set(vars(logging.LogRecord("", 0, "", 0, "", (), None))) | {"message", "asctime", "taskName",
                                                                       "color_message"}


def where(tb, frames=6):
    """The last few stack frames as file:line:function, newest first, without any values."""
    if tb is None:
        return None
    return " < ".join(f"{os.path.basename(f.filename)}:{f.lineno}:{f.name}"
                      for f in reversed(traceback.extract_tb(tb)[-frames:]))


def http_status(error):
    """The HTTP status behind an exception (requests, httpx), also when another exception wraps it."""
    while error is not None:
        status = getattr(getattr(error, "response", None), "status_code", None)
        if status is not None:
            return status
        error = error.__cause__ or error.__context__
    return None


def error_fields(error):
    """Searchable details of an exception: its type, a short text and where it happened."""
    fields = {"error_type": type(error).__name__, "error": str(error)[:300], "where": where(error.__traceback__)}
    status = http_status(error)
    if status is not None:
        fields["http_status"] = status
    return fields


class JsonFormatter(logging.Formatter):
    def __init__(self, secrets=()):
        super().__init__()
        self.secrets = [s for s in secrets if s and len(s) >= 8]

    def format(self, record):
        line = {"level": LEVELS.get(record.levelname, "info"), "message": record.getMessage(),
                "logger": record.name}
        for key, value in vars(record).items():
            if key not in _STANDARD and not key.startswith("_") and value is not None:
                line[key] = value
        if record.exc_info and record.exc_info[1] is not None:
            for key, value in error_fields(record.exc_info[1]).items():
                line.setdefault(key, value)
        text = json.dumps(line, default=str, ensure_ascii=False)
        for secret in self.secrets:
            text = text.replace(secret, "[redacted]")
        return text


def setup(level=None, secrets=(), quiet=("urllib3", "httpx", "httpcore"), stream=None):
    """Send all logging, warnings and uncaught exceptions to stdout as JSON. Call once, first thing."""
    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(JsonFormatter(secrets))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel((level or os.environ.get("LOG_LEVEL") or "INFO").upper())
    # Libraries that set up their own handlers (often on stderr, often at import) go through this one
    # instead. For uvicorn, also pass log_config=None to uvicorn.run(), or it adds its own back.
    names = set(logging.root.manager.loggerDict) | {"uvicorn", "uvicorn.error", "uvicorn.access"}
    for name in names:
        other = logging.getLogger(name)
        if other.handlers:
            other.handlers[:] = []
            other.propagate = True
    for name in quiet:
        logging.getLogger(name).setLevel(logging.WARNING)
    logging.captureWarnings(True)

    crash = logging.getLogger("crash")

    def excepthook(kind, error, tb):
        if issubclass(kind, KeyboardInterrupt):
            return sys.__excepthook__(kind, error, tb)
        crash.critical("Uncaught exception; the process stops", exc_info=(kind, error, tb),
                       extra={"event": "crash"})

    def thread_excepthook(args):
        if args.exc_type is SystemExit:
            return
        crash.error("Uncaught exception in a thread", exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
                    extra={"event": "thread_crash", "thread": getattr(args.thread, "name", None)})

    sys.excepthook = excepthook
    threading.excepthook = thread_excepthook
    return root


def startup(log, message="Starting", **fields):
    """One line at start-up with the deployed commit, so a log line can be tied to the code."""
    log.info(message, extra={"event": "startup",
                             "commit": (os.environ.get("RAILWAY_GIT_COMMIT_SHA") or "")[:8] or None,
                             "deployment": os.environ.get("RAILWAY_DEPLOYMENT_ID"), **fields})

