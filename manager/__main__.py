import threading
import webbrowser

import uvicorn

from .server import app

if __name__ == "__main__":
    threading.Timer(1, webbrowser.open, args=("http://127.0.0.1:8765/",)).start()
    uvicorn.run(app, host="127.0.0.1", port=8765, access_log=False, proxy_headers=False)
