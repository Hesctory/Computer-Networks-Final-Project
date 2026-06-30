"""GreenCtl wire format: pack/unpack the 5-byte header + JSON payload.

Frame layout on the TCP stream:

    | PROTO_ID (2) | MSG_TYPE (1) | PAYLOAD_LEN (2) | JSON ... \n |
                                    ^----- big-endian -----^
    PAYLOAD_LEN counts the JSON bytes *including* the trailing '\n'.

The trailing '\n' delimits messages for easy human debugging, but framing is
driven authoritatively by PAYLOAD_LEN so a reader knows exactly how many bytes
to consume. recv_exact() handles TCP short reads (one recv() is NOT one message).
"""

from __future__ import annotations

import json
import socket
import struct

from . import messages


class ProtocolError(Exception):
    """Raised on a malformed frame (bad magic id, truncated stream, bad JSON)."""


def pack(msg_type: int, payload: dict) -> bytes:
    """Serialize a message to bytes ready to send over the socket."""
    body = json.dumps(payload).encode("utf-8") + b"\n"
    if len(body) > 0xFFFF:
        raise ProtocolError(f"payload too large: {len(body)} bytes")
    header = struct.pack(
        messages.HEADER_FORMAT, messages.PROTO_ID, msg_type, len(body)
    )
    return header + body


def recv_exact(sock: socket.socket, n: int) -> bytes:
    """Read exactly n bytes from sock, looping over TCP short reads.

    Returns b"" if the peer closed the connection before any of the n bytes
    arrived; raises ProtocolError if the stream ends mid-frame.
    """
    chunks = []
    remaining = n
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            if not chunks:
                return b""
            raise ProtocolError("connection closed mid-frame")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def recv_message(sock: socket.socket) -> tuple[int, dict] | None:
    """Read one full GreenCtl message from sock.

    Returns (msg_type, payload_dict), or None if the peer closed cleanly
    between messages.
    """
    header = recv_exact(sock, messages.HEADER_SIZE)
    if header == b"":
        return None
    proto_id, msg_type, payload_len = struct.unpack(messages.HEADER_FORMAT, header)
    if proto_id != messages.PROTO_ID:
        raise ProtocolError(f"bad PROTO_ID: 0x{proto_id:04X}")
    body = recv_exact(sock, payload_len)
    if body == b"" and payload_len > 0:
        raise ProtocolError("connection closed before payload")
    try:
        payload = json.loads(body.rstrip(b"\n").decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ProtocolError(f"invalid JSON payload: {exc}") from exc
    return msg_type, payload


def send_message(sock: socket.socket, msg_type: int, payload: dict) -> None:
    """Pack and send a full message over sock."""
    sock.sendall(pack(msg_type, payload))
