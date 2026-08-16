#!/usr/bin/env python3
import ssl
from pathlib import Path


def ssl_context():
    """Build an SSL context that works with macOS Python installs."""
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass

    for cert_file in (
        "/etc/ssl/cert.pem",
        "/private/etc/ssl/cert.pem",
        "/etc/ssl/certs/ca-certificates.crt",
    ):
        if Path(cert_file).exists():
            return ssl.create_default_context(cafile=cert_file)

    ctx = ssl.create_default_context()
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED
    return ctx
