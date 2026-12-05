"""Postfix policy for per-identity recipient quotas."""
import os
import socketserver
import sqlite3
import time
from email import policy
from email.parser import HeaderParser
from email.utils import formataddr
from threading import Thread

import Milter
from contextlib import closing
from pathlib import Path

DATA = Path("/var/lib/infra-mail/policy.sqlite3")
LIMIT = int(os.environ.get("RELAY_RECIPIENTS_PER_MINUTE", "30"))


def evaluate(attributes):
    user = attributes.get("sasl_username")
    if not user:
        return "REJECT SMTP authentication required"
    bucket = int(time.time()) // 60
    with closing(sqlite3.connect(DATA, timeout=5)) as connection, connection:
        connection.execute("DELETE FROM quota WHERE minute < ?", (bucket - 1,))
        cursor = connection.execute(
            """INSERT INTO quota (identity, minute, recipients) VALUES (?, ?, 1)
               ON CONFLICT (identity, minute) DO UPDATE SET recipients = recipients + 1
               WHERE recipients < ?""",
            (user, bucket, LIMIT),
        )
        if cursor.rowcount == 0:
            return "451 4.7.1 Recipient quota exceeded"
    return "DUNNO"


class PolicyHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(15)
        attributes = {}
        for line in self.rfile:
            if not line.strip():
                try:
                    action = evaluate(attributes)
                except sqlite3.Error:
                    action = "451 4.3.0 Policy temporarily unavailable"
                self.wfile.write(f"action={action}\n\n".encode())
                attributes.clear()
                continue
            key, _, value = line.decode(errors="replace").strip().partition("=")
            attributes[key] = value


class QuotaServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True


class SenderFilter(Milter.Base):
    """Protect the external sender using the authenticated original envelope."""

    ORIGINAL = "team@nucleotecnologico.es"
    EXTERNAL = "info@sistenovo.es"

    def envfrom(self, sender, *parameters):
        self.authorized = (
            bool(self.getsymval("{auth_authen}"))
            and sender.strip("<>").casefold() == self.ORIGINAL
        )
        self.seen_from = False
        self.replacement = None
        return Milter.CONTINUE

    def reject_from(self):
        self.setreply("550", "5.7.1", "From header is not authorized")
        return Milter.REJECT

    def header(self, name, value):
        if name.lower() != "from":
            return Milter.CONTINUE
        if self.seen_from:
            return self.reject_from()
        self.seen_from = True
        parsed = HeaderParser(policy=policy.default).parsestr(f"From: {value}\n\n")["From"]
        if parsed.defects or not parsed.addresses:
            return self.reject_from()
        addresses = [address.addr_spec.casefold() for address in parsed.addresses]
        if self.EXTERNAL in addresses:
            return self.reject_from()
        if self.ORIGINAL in addresses:
            if not self.authorized or addresses != [self.ORIGINAL]:
                return self.reject_from()
            self.replacement = formataddr((parsed.addresses[0].display_name, self.EXTERNAL))
        return Milter.CONTINUE

    def eom(self):
        if self.replacement is not None:
            self.chgheader("From", 1, self.replacement)
        return Milter.CONTINUE


if __name__ == "__main__":
    if LIMIT < 1:
        raise ValueError("RELAY_RECIPIENTS_PER_MINUTE must be positive")
    with closing(sqlite3.connect(DATA)) as connection, connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS quota (
                identity TEXT, minute INTEGER, recipients INTEGER,
                PRIMARY KEY (identity, minute)
            )"""
        )
    Milter.factory = SenderFilter
    Milter.set_flags(Milter.CHGHDRS)
    with QuotaServer(("127.0.0.1", 10031), PolicyHandler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        Milter.runmilter("infra-mail-sender", "inet:10032@127.0.0.1", 30)
