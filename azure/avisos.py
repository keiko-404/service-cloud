import json
from http.server import BaseHTTPRequestHandler, HTTPServer

class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 256000:
            self.send_error(400)
            return
        try:
            notice = json.loads(self.rfile.read(size))
            for alert in notice["alerts"]:
                print(json.dumps({"estado": alert["status"], "alerta": alert["labels"]["alertname"],
                                  "inicio": alert["startsAt"], "fin": alert["endsAt"]}), flush=True)
        except (ValueError, KeyError, TypeError):
            self.send_error(400)
            return
        self.send_response(200)
        self.end_headers()

HTTPServer(("", 8080), Receiver).serve_forever()
