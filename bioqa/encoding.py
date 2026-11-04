"""MCP uses UTF-8 regardless of the host console's Windows code page."""
import sys


def configure_utf8_streams():
    for name in ('stdin', 'stdout', 'stderr'):
        stream = getattr(sys, name)
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
