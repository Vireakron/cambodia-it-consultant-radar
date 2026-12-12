import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from app import app as flask_app
    import_error = None
except Exception:
    flask_app = None
    import_error = traceback.format_exc()

PREFIX = "/consultant-radar"

def application(environ, start_response):
    if import_error:
        start_response("500 Internal Server Error", [("Content-Type", "text/plain; charset=utf-8")])
        body = f"Python executable: {sys.executable}\n\n{import_error}"
        return [body.encode("utf-8")]

    path_info = environ.get("PATH_INFO", "")
    if path_info.startswith(PREFIX):
        environ["SCRIPT_NAME"] = PREFIX
        environ["PATH_INFO"] = path_info[len(PREFIX):] or "/"
    return flask_app(environ, start_response)