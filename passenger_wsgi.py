import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app as flask_app

PREFIX = "/consultant-radar"

def application(environ, start_response):
    path_info = environ.get("PATH_INFO", "")
    if path_info.startswith(PREFIX):
        environ["SCRIPT_NAME"] = PREFIX
        environ["PATH_INFO"] = path_info[len(PREFIX):] or "/"
    return flask_app(environ, start_response)