"""Real-time Douyin WebSocket comment service using clean callback API."""
import sys, os, json, time, threading, re
from datetime import datetime, timezone

_recent_comments = []
_lock = threading.Lock()
MAX_COMMENTS = 200
_running = False
_current_room_id = "646454278948"


def get_recent_comments(limit=50):
    with _lock:
        return list(_recent_comments[-limit:])


def add_comment(ctype, user, text, extra=None):
    comment = {"type": ctype, "user": user, "text": text,
               "time": datetime.now(timezone.utc).isoformat(), "extra": extra or {}}
    with _lock:
        _recent_comments.append(comment)
        if len(_recent_comments) > MAX_COMMENTS:
            _recent_comments.pop(0)


def start_ws_service(room_id="646454278948"):
    global _running, _current_room_id
    _current_room_id = room_id
    if _running:
        return
    _running = True

    def _run():
        import logging as log
        ws_log = log.getLogger("ws_service")
        while True:
            try:
                fetcher_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "DouyinLiveWebFetcher-main"))
                sys.path.insert(0, fetcher_dir)
                os.chdir(fetcher_dir)
                from liveMan import DouyinLiveWebFetcher
                def on_msg(ctype, user, text, extra=None):
                    add_comment(ctype, user, text, extra)
                fetcher = DouyinLiveWebFetcher(room_id)
                fetcher.set_callback(on_msg)
                fetcher.start()
            except Exception as e:
                ws_log.error(f"WebSocket died, restarting in 10s: {e}")
                time.sleep(10)

    threading.Thread(target=_run, daemon=True).start()
    return True


def stop_ws_service():
    global _running
    _running = False
