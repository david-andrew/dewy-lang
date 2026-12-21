"""A small Debug Adapter Protocol client: drive a debug adapter headlessly, as an editor would."""
import glob
import json
import os
import queue
import re
import socket
import subprocess
import threading
import time
from tests.waiting import patience


def codelldb():
    """CodeLLDB's adapter: DEWY_CODELLDB, ~/.cache/dewy/codelldb (its .vsix's extension/, unpacked),
    or an editor's installed extension; else None."""
    places = [os.environ.get('DEWY_CODELLDB') or '', os.path.expanduser('~/.cache/dewy/codelldb/adapter/codelldb'),
              *sorted(glob.glob(os.path.expanduser('~/.vscode*/extensions/vadimcn.vscode-lldb-*/adapter/codelldb')))]
    return next((found for found in places if found and os.access(found, os.X_OK)), None)


class DapError(AssertionError):
    pass


class Dap:
    """Requests and events over a byte stream pair (an adapter's stdio, or a socket)."""

    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer
        self.seq = 0
        self.messages = queue.Queue()
        self.events = []
        self.responses = {}
        threading.Thread(target=self.pump, daemon=True).start()

    def pump(self):
        try:
            while True:
                header = b''
                while not header.endswith(b'\r\n\r\n'):
                    byte = self.reader(1)
                    if not byte:
                        return
                    header += byte
                length = int(re.search(rb'Content-Length: (\d+)', header).group(1))
                body = b''
                while len(body) < length:
                    chunk = self.reader(length - len(body))
                    if not chunk:
                        return
                    body += chunk
                self.messages.put(json.loads(body))
        except (OSError, ValueError):
            return
        finally:
            self.messages.put(None)

    def send(self, command, arguments=None):
        self.seq += 1
        message = {'seq': self.seq, 'type': 'request', 'command': command}
        if arguments is not None:
            message['arguments'] = arguments
        body = json.dumps(message).encode()
        self.writer(b'Content-Length: %d\r\n\r\n' % len(body) + body)
        return self.seq

    def next_message(self, deadline):
        try:
            message = self.messages.get(timeout=max(0.1, deadline - time.time()))
        except queue.Empty:
            raise DapError('timed out waiting for the debug adapter') from None
        if message is None:
            raise DapError('the debug adapter closed the connection')
        if message['type'] == 'event':
            self.events.append(message)
        elif message['type'] == 'response':
            self.responses[message['request_seq']] = message
        return message

    def response(self, seq, timeout=60):
        deadline = time.time() + patience(timeout)
        while seq not in self.responses:
            self.next_message(deadline)
        return self.responses.pop(seq)

    def request(self, command, arguments=None, timeout=60):
        reply = self.response(self.send(command, arguments), timeout)
        if not reply['success']:
            raise DapError(f'{command} failed: {reply.get("message")}')
        return reply.get('body') or {}

    def event(self, name, timeout=60):
        deadline = time.time() + patience(timeout)
        while True:
            for index, event in enumerate(self.events):
                if event['event'] == name:
                    del self.events[index]
                    return event.get('body') or {}
            self.next_message(deadline)


    def until(self, ready, timeout=60):
        """Read messages until ready(events) holds (what an event waits for can arrive after another event)."""
        deadline = time.time() + patience(timeout)
        while not ready(self.events):
            self.next_message(deadline)


def socket_adapter(command, port, timeout=30):
    """Start an adapter that listens on port; return its process and a client connected to it."""
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + patience(timeout)
    while True:
        try:
            link = socket.create_connection(('127.0.0.1', port), timeout=patience(5))
            break
        except OSError:
            if time.time() > deadline or process.poll() is not None:
                process.kill()
                raise DapError('the debug adapter did not start') from None
            time.sleep(0.1)
    link.settimeout(None)
    return process, Dap(link.recv, link.sendall)


def stdio_adapter(command):
    """Start an adapter that speaks on its standard input and output."""
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def write(data):
        process.stdin.write(data)
        process.stdin.flush()

    return process, Dap(process.stdout.read, write)
