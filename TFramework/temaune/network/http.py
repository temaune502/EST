# http.py
import requests
from pathlib import Path
from ..managers.logger import Logger

class HttpClient:
    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.logger = Logger.get_instance()

    def get(self, url: str, **kwargs):
        try:
            response = requests.get(url, timeout=self.timeout, **kwargs)
            response.raise_for_status()
            return response.json() if "application/json" in response.headers.get("Content-Type", "") else response.text
        except Exception as e:
            self.logger.error(f"HTTP GET error: {url} - {e}")
            return None

    def post(self, url: str, data: dict = None, json: dict = None, **kwargs):
        try:
            response = requests.post(url, data=data, json=json, timeout=self.timeout, **kwargs)
            response.raise_for_status()
            return response.json() if "application/json" in response.headers.get("Content-Type", "") else response.text
        except Exception as e:
            self.logger.error(f"HTTP POST error: {url} - {e}")
            return None

    def download(self, url: str, path: str | Path):
        try:
            response = requests.get(url, timeout=self.timeout, stream=True)
            response.raise_for_status()
            with open(path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            return True
        except Exception as e:
            self.logger.error(f"Download error: {url} - {e}")
            return False
