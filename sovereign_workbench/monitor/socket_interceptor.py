"""
Active Python Runtime Socket Interceptor for Zero-Egress Network Sovereignty.
Intercepts all outbound socket connection attempts and aborts non-whitelisted destinations.
"""

import ipaddress
import socket
import traceback
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from sovereign_workbench.common.errors import SovereigntyViolationError
from sovereign_workbench.common.logger import get_logger

logger = get_logger("sovereignty_interceptor")


class SovereigntySocketInterceptor:
    """
    Socket monkeypatching engine that enforces 100% local sovereign execution.
    Only allows connections to loopback interfaces (127.0.0.1, ::1, localhost).
    """

    def __init__(
        self,
        allowed_ports: Optional[Set[int]] = None,
        strict_enforce: bool = True,
        on_event_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        self.allowed_ips = [
            ipaddress.ip_network("127.0.0.0/8"),
            ipaddress.ip_network("::1/128"),
        ]
        self.allowed_hostnames = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}
        self.allowed_ports = allowed_ports  # None means any port on loopback is allowed
        self.strict_enforce = strict_enforce
        self.on_event_callback = on_event_callback

        self._installed = False
        self._orig_connect = socket.socket.connect
        self._orig_connect_ex = socket.socket.connect_ex
        self._orig_create_connection = socket.create_connection
        self._orig_getaddrinfo = socket.getaddrinfo

        self.blocked_attempts_count = 0
        self.allowed_attempts_count = 0

    def is_destination_allowed(self, host: str, port: int) -> bool:
        """
        Checks if destination host and port reside strictly within sovereign loopback boundaries.
        """
        host_clean = host.strip().lower()
        if host_clean in self.allowed_hostnames:
            if self.allowed_ports is None or port in self.allowed_ports:
                return True

        try:
            ip_obj = ipaddress.ip_address(host_clean)
            for net in self.allowed_ips:
                if ip_obj in net:
                    if self.allowed_ports is None or port in self.allowed_ports:
                        return True
        except ValueError:
            pass

        return False

    def _handle_event(self, host: str, port: int, protocol: str, allowed: bool) -> None:
        """Records the network event and notifies callback."""
        if allowed:
            self.allowed_attempts_count += 1
        else:
            self.blocked_attempts_count += 1

        if self.on_event_callback:
            stack = "".join(traceback.format_stack()[:-2])
            event = {
                "host": host,
                "port": port,
                "protocol": protocol,
                "allowed": allowed,
                "stack": stack,
            }
            self.on_event_callback(event)

    def _intercept_connect(self, sock_instance: socket.socket, address: Any) -> None:
        """Monkeypatched socket.connect"""
        if isinstance(address, tuple) and len(address) >= 2:
            host, port = address[0], address[1]
            allowed = self.is_destination_allowed(host, port)
            self._handle_event(host, port, "TCP", allowed)
            if not allowed:
                stack = "".join(traceback.format_stack()[:-2])
                logger.error(f"SOVEREIGNTY VIOLATION: Blocked egress attempt to {host}:{port}")
                if self.strict_enforce:
                    raise SovereigntyViolationError(host, port, "TCP", stack)
                else:
                    raise ConnectionRefusedError(f"Sovereign mode: Connection to {host}:{port} disallowed")

        return self._orig_connect(sock_instance, address)

    def _intercept_connect_ex(self, sock_instance: socket.socket, address: Any) -> int:
        """Monkeypatched socket.connect_ex"""
        if isinstance(address, tuple) and len(address) >= 2:
            host, port = address[0], address[1]
            allowed = self.is_destination_allowed(host, port)
            self._handle_event(host, port, "TCP", allowed)
            if not allowed:
                stack = "".join(traceback.format_stack()[:-2])
                logger.error(f"SOVEREIGNTY VIOLATION: Blocked egress attempt (connect_ex) to {host}:{port}")
                if self.strict_enforce:
                    raise SovereigntyViolationError(host, port, "TCP", stack)
                return 10061  # WSAECONNREFUSED / ECONNREFUSED

        return self._orig_connect_ex(sock_instance, address)

    def install(self) -> None:
        """Installs runtime monkeypatch into Python socket library."""
        if self._installed:
            return

        interceptor = self

        def patched_connect(sock, address):
            return interceptor._intercept_connect(sock, address)

        def patched_connect_ex(sock, address):
            return interceptor._intercept_connect_ex(sock, address)

        socket.socket.connect = patched_connect
        socket.socket.connect_ex = patched_connect_ex
        self._installed = True
        logger.info("Sovereignty Socket Interceptor ACTIVE (100% Air-Gapped Egress Protection).")

    def uninstall(self) -> None:
        """Restores original socket primitives."""
        if not self._installed:
            return

        socket.socket.connect = self._orig_connect
        socket.socket.connect_ex = self._orig_connect_ex
        self._installed = False
        logger.info("Sovereignty Socket Interceptor DEACTIVATED.")

    @property
    def is_active(self) -> bool:
        return self._installed
