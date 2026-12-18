import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import aws_backend as db
import weather_advisor as wa
import ui_theme as ui

class ColdCircleHandler(SimpleHTTPRequestHandler):
    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/state":
            qs = parse_qs(parsed.query)
            grace = int(qs.get("grace", ["15"])[0])
            _, aws_status, _ = db.init_aws_resources()
            records = [db.update_checkin_action(r["checkin_id"], "EVALUATE", grace) for r in db.list_checkins()]
            self._send_json({"aws_status": aws_status, "records": records, "faqs": ui.FAQ_ANSWERS})
        elif parsed.path == "/api/weather":
            qs = parse_qs(parsed.query)
            city = qs.get("city", ["Chennai"])[0]
            age = qs.get("age", ["Seniors (60+)"])[0]
            demo = qs.get("demo", ["true"])[0].lower() == "true"
            adv = wa.fetch_cold_wave_advisory(city, age, demo)
            adv["translations"] = {
                "English": adv["advisory"],
                "Telugu": ui.translate_brief(adv["advisory"], adv["severity"], "Telugu (తెలుగు)"),
                "Tamil": ui.translate_brief(adv["advisory"], adv["severity"], "Tamil (தமிழ்)"),
                "Hindi": ui.translate_brief(adv["advisory"], adv["severity"], "Hindi (हिंदी)"),
            }
            self._send_json(adv)
        else:
            if parsed.path == "/":
                self.path = "/index.html"
            super().do_GET()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        if self.path == "/api/create":
            rec = db.create_checkin(
                data.get("checkin_type", "JOURNEY"),
                data["person_name"],
                data["location_note"],
                int(data.get("minutes", 1)),
                data["contact1_email"],
                data["contact2_email"],
                data.get("age_group", "Adult (13-59)"),
                data.get("weather_summary", ""),
            )
            self._send_json({"ok": True, "record": rec})
        elif self.path == "/api/action":
            smtp = {"sender": data.get("smtp_sender", ""), "password": data.get("smtp_pass", "")}
            rec = db.update_checkin_action(
                data["checkin_id"],
                data["action"],
                int(data.get("grace", 15)),
                data.get("custom_note", ""),
                smtp if smtp["sender"] else None,
            )
            self._send_json({"ok": True, "record": rec})
        elif self.path == "/api/explain":
            ans = ui.ask_bedrock_app_explainer(data.get("question", ""))
            self._send_json({"answer": ans})

if __name__ == "__main__":
    print("ColdCircle Life360-Style Web App running at http://localhost:8000")
    ThreadingHTTPServer(("0.0.0.0", 8000), ColdCircleHandler).serve_forever()
