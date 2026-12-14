"""Verify a real mutual-TLS handshake using MeshWeaver certificates."""

import asyncio
from pathlib import Path

from meshweaver.network.tcp import (
    build_client_ssl_context,
    build_server_ssl_context,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CERT_DIR = PROJECT_ROOT / "certs"


async def main() -> None:
    server_context = build_server_ssl_context(
        str(CERT_DIR / "node.crt"),
        str(CERT_DIR / "node.key"),
        str(CERT_DIR / "ca.crt"),
    )
    client_context = build_client_ssl_context(
        str(CERT_DIR / "node.crt"),
        str(CERT_DIR / "node.key"),
        str(CERT_DIR / "ca.crt"),
    )

    client_certificate_received = asyncio.Event()
    received_certificate = []

    async def handle_client(reader, writer):
        ssl_object = writer.get_extra_info("ssl_object")
        certificate = ssl_object.getpeercert() if ssl_object else None

        received_certificate.append(certificate)
        client_certificate_received.set()

        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(
        handle_client,
        "127.0.0.1",
        0,
        ssl=server_context,
    )

    try:
        port = server.sockets[0].getsockname()[1]

        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(
                "127.0.0.1",
                port,
                ssl=client_context,
                server_hostname="localhost",
            ),
            timeout=10,
        )

        await asyncio.wait_for(
            client_certificate_received.wait(),
            timeout=5,
        )

        ssl_object = writer.get_extra_info("ssl_object")
        server_certificate = ssl_object.getpeercert() if ssl_object else None

        assert server_certificate, "Client could not verify the server certificate"
        assert received_certificate[0], (
            "Server did not receive a verified client certificate"
        )

        print("PASS: TLS handshake completed")
        print("PASS: Client verified server certificate")
        print("PASS: Server received client certificate")
        print("PASS: Mutual TLS handshake verified")

        writer.close()
        await writer.wait_closed()

    finally:
        server.close()
        await server.wait_closed()


if __name__ == "__main__":
    asyncio.run(main())
