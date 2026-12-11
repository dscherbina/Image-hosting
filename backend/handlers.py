from http.server import BaseHTTPRequestHandler


def health(request: BaseHTTPRequestHandler):
    request.send_json({"success": True})