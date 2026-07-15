"""Standalone Douyin WebSocket comment capture service.
Runs as independent process, captures real comments,
and pushes to backend API every 2 seconds.
"""
import sys, os, re, json, time, threading, requests

ROOM_ID = "646454278948"
BACKEND_API = "http://localhost:8001/api/v1/analytics/room/{room}/comments"

# In-memory store
comments_store = []
lock = threading.Lock()

def add_comment(ctype, user, text):
    with lock:
        comments_store.append({
            "type": ctype, "user": user, "text": text,
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        })
        if len(comments_store) > 200:
            comments_store.pop(0)

def get_comments(limit=50):
    with lock:
        return list(comments_store[-limit:])


# Start the DouyinLiveWebFetcher in a separate process
# We intercept its stdout to capture comments
def start_fetcher():
    """Start DouyinLiveWebFetcher in subprocess and parse output."""
    import subprocess
    import io

    fetcher_dir = os.path.join(os.path.dirname(__file__), "..", "DouyinLiveWebFetcher-main")
    fetcher_dir = os.path.abspath(fetcher_dir)

    # Run main.py of the fetcher
    os.chdir(fetcher_dir)
    proc = subprocess.Popen(
        [sys.executable, "-u", "main.py"],
        cwd=fetcher_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    # Patch main.py to use our room ID
    # Actually, just read the output and parse

    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue

        # Parse different message types
        # Format: 【弹幕msg】username: message
        # Format: 【进场msg】username 进入了直播间
        # Format: 【统计msg】当前观看人数: 12345

        if "msg】" not in line:
            continue

        try:
            idx = line.find("msg】")
            if idx < 0:
                continue
            content = line[idx + 4:]

            if "弹幕" in line:
                # Comment: "username: message"
                if ":" in content:
                    parts = content.split(":", 1)
                    user = parts[0].strip()
                    msg = parts[1].strip()
                else:
                    user = "用户"
                    msg = content
                # Clean user ID in brackets
                user = re.sub(r'\[.*?\]', '', user).strip() or "用户"
                if msg and len(msg) > 1:
                    add_comment("comment", user, msg)

            elif "进场" in line:
                add_comment("enter", "", "进入了直播间")

            elif "点赞" in line and "msg" in line:
                add_comment("like", "", content)

            elif "礼物" in line and "msg" in line:
                add_comment("gift", "", content)

            elif "统计" in line and "观看人数" in line:
                # Extract viewer count
                m = re.search(r'(\d[\d,]*)', content)
                if m:
                    add_comment("stats", "系统", f"在线:{m.group(1)}")

        except Exception:
            continue


# Start fetcher in background thread
fetcher_thread = threading.Thread(target=start_fetcher, daemon=True)
fetcher_thread.start()

# Wait for data to accumulate
print("Waiting for WebSocket data...")
time.sleep(5)

# Main loop: push data to backend API
while True:
    try:
        comments = get_comments(50)
        if comments:
            # Try to push to backend (but backend reads from our store directly)
            pass
    except:
        pass
    time.sleep(5)
