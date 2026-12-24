"""Conversation between PyPAM and what runs in the container, apart from the terminal.

Each message is a line of JSON. When it has "size", that many bytes follow it.
"""

import json
import os
import socket
from threading import RLock

PATH = "/channel/socket"
PIECE = 65536


class Channel:
    def __init__(self):
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.connect(PATH)
        self.reader = self.socket.makefile("rb")
        self.lock = RLock()     # the student's program may have threads

    def receive(self, folder):
        """Saves the files in the folder, in pieces to use little memory, and returns the request."""
        while True:
            message = json.loads(self.reader.readline())
            if message["t"] != "file":
                return message
            missing = message["size"]
            with open(os.path.join(folder, message["name"]), "wb") as file:
                while missing:
                    piece = self.reader.read(min(PIECE, missing))
                    file.write(piece)
                    missing -= len(piece)

    def send(self, kind, data=None, **fields):
        with self.lock:
            if data is not None:
                fields["size"] = len(data)
            self.socket.sendall(json.dumps({"t": kind, **fields}).encode() + b"\n")
            if data:
                self.socket.sendall(data)

    def send_file(self, name, path):
        with self.lock, open(path, "rb") as file:
            size = os.fstat(file.fileno()).st_size
            self.socket.sendall(json.dumps({"t": "file", "name": name, "size": size}).encode() + b"\n")
            self.socket.sendfile(file, count=size) if size else None
