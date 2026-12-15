"""WebSocket text messages are UTF-8 (RFC 6455 8.1): one that is not fails the connection with
close code 1007 and the peer leaves, as any connection that ends; a character split between
fragments is one character. A binary message's text is "" when its bytes are not UTF-8, so
NetEvent.text is always valid. (lib/net.jo __net_parse, __ws_invalid_text, __net_msg)"""
import selectors
import socket
import struct
import subprocess

import pytest

from tests.test_core_network import build, compiler, environment, free_port, stop  # noqa: F401
from tests.waiting import patience

SERVER = '''import net
from p"@lib/core/os.jo" import time_ns
main=(args:array<string>):>void=>{
    let port=int64(args.get(1) ?? "") ?? 0
    if not net.listen(port) exit(1)
    printl("ready")
    let deadline=time_ns()+10000000000
    loop time_ns() <? deadline {
        loop event in net.receive() {
            if event.kind =? net.NetKind.message {
                printl("message {event.data.length} [{event.text}]")
            } else if event.kind =? net.NetKind.left {
                printl("left: {net.why(event.peer)}")
                exit(0)
            }
        }
        sleep(1ms);
    }
    exit(2)
}
'''


@pytest.fixture(scope='module')
def server_binary(compiler, tmp_path_factory):
    work = tmp_path_factory.mktemp('websocket-utf8')
    source = work / 'main.dewy'
    source.write_text(SERVER)
    binary = work / 'server'
    build(compiler, source, binary)
    return binary


def session(binary, frames):
    """Connect, send the frames (op, payload), and give what came back and what the server printed."""
    port = free_port()
    server = subprocess.Popen([binary, str(port)], env=environment(), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(server.stdout, selectors.EVENT_READ)
            assert selector.select(10), 'server did not become ready'
        assert server.stdout.readline() == 'ready\n'
        with socket.create_connection(('127.0.0.1', port), timeout=patience(5)) as peer:
            peer.sendall(b'GET / HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                         b'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n')
            reply = b''
            while b'\r\n\r\n' not in reply:
                reply += peer.recv(4096)
            assert reply.startswith(b'HTTP/1.1 101'), reply
            received = reply.split(b'\r\n\r\n', 1)[1]
            for op, payload in frames:
                peer.sendall(bytes([op, 0x80 | len(payload)]) + bytes(4) + payload)
            # (every session ends with the server closing: a close frame answered, or 1007)
            while part := peer.recv(4096):
                received += part
        out, _ = server.communicate(timeout=patience(10))
        return received, out
    finally:
        stop(server)


def test_websocket_split_character_is_one(server_binary):
    # 'é' (c3 a9) split between a text frame and its continuation; then a binary message of
    # bytes that are not UTF-8, delivered with "" for its text
    received, out = session(server_binary, [(0x01, b'caf\xc3'), (0x80, b'\xa9!'), (0x82, b'\xff\x00'), (0x88, b'')])
    assert out.splitlines()[:2] == ['message 6 [café!]', 'message 2 []']
    assert not received.startswith(b'\x88\x02\x03\xef'), received


@pytest.mark.parametrize('frames', [
    [(0x81, b'a\xffb')],
    [(0x01, b'ok \xe2'), (0x80, b'\x28 no')],        # a character cut short across frames
    [(0x81, b'\xed\xa0\x80')],                        # a surrogate's encoding
], ids=['one-frame', 'fragments', 'surrogate'])
def test_websocket_invalid_text_fails_with_1007(server_binary, frames):
    received, out = session(server_binary, frames)
    assert received[:4] == b'\x88\x02' + struct.pack('!H', 1007), received
    assert not [line for line in out.splitlines() if line.startswith('message ')], out
    assert out.splitlines()[-1] == 'left: it sent a text message that is not UTF-8 (WebSocket close 1007)'
