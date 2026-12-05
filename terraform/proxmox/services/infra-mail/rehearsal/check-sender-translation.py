"""Verify the outbound envelope and message captured by isolated Mailpit."""

from email.message import EmailMessage
from email.parser import BytesParser
from email import policy
from pathlib import Path
import json
import smtplib
import ssl
import subprocess
import sys
import time
from urllib.request import urlopen


OLD = "team@nucleotecnologico.es"
NEW = "info@sistenovo.es"
OTHER = "other@example.test"
FIXTURE = Path("/etc/infra-mail/private")
API = "http://127.0.0.1:8025/api/v1"


def message(subject, sender):
    mail = EmailMessage()
    mail["Subject"] = subject
    mail["From"] = sender
    # Usar el remitente anterior también como destinatario y Reply-To detecta
    # cualquier reescritura que alcance otra clase de direcciones.
    mail["To"] = OLD
    mail["Reply-To"] = f"Respuestas <{OLD}>"
    mail.set_content("Prueba sintética de traducción SMTP.")
    return mail


def submit(subject, envelope, sender, identity, rejected=(), reject_header=False):
    ca = ssl.create_default_context(cafile=str(FIXTURE / "tls.crt"))
    with smtplib.SMTP("127.0.0.1", 587, timeout=10) as client:
        client.starttls(context=ca)
        client.login(identity, (FIXTURE / f"{identity}.fixture").read_text())
        for address in rejected:
            client.mail(address)
            assert client.rcpt(OLD)[0] == 553, address
            client.rset()
        try:
            client.send_message(message(subject, sender), from_addr=envelope, to_addrs=[OLD])
        except smtplib.SMTPDataError as error:
            if not reject_header or error.smtp_code != 550:
                raise
            assert b"From header is not authorized" in error.smtp_error
        else:
            assert not reject_header, f"From no autorizado aceptado: {subject}"


def captured(subject):
    for _ in range(20):
        with urlopen(f"{API}/messages", timeout=3) as response:
            rows = json.load(response)["messages"]
        for row in rows:
            if row["Subject"] == subject:
                with urlopen(f"{API}/message/{row['ID']}/raw", timeout=3) as response:
                    return BytesParser(policy=policy.default).parse(response)
        time.sleep(1)
    raise AssertionError(f"Mailpit no capturó {subject}")


def assert_delivery(subject, envelope, address, name=""):
    mail = captured(subject)
    if envelope:
        assert str(mail["Return-Path"]) == f"<{envelope}>"
    else:
        assert mail["Return-Path"] in (None, "<>")
    author, = mail["From"].addresses
    assert (author.addr_spec, author.display_name) == (address, name)
    assert [item.addr_spec for item in mail["To"].addresses] == [OLD]
    assert mail["Bcc"] is None
    assert str(mail["Reply-To"]) == f"Respuestas <{OLD}>"


mode = sys.argv[1]
if mode == "active":
    submit("Migrated CRM", OLD, OLD, "crm-migration", rejected=(NEW, OTHER))
    assert_delivery("Migrated CRM", NEW, NEW)
    submit("Migrated GoTrue", OLD, f"CRM <{OLD}>", "gotrue-migration")
    assert_delivery("Migrated GoTrue", NEW, NEW, "CRM")
    submit("Unrelated sender", OTHER, OTHER, "other-migration")
    assert_delivery("Unrelated sender", OTHER, OTHER)
    for identity, sender in (
        ("spoof-old", OLD),
        ("spoof-new", NEW),
        ("spoof-named-old", f"CRM <{OLD}>"),
        ("spoof-named-new", f"CRM <{NEW}>"),
    ):
        submit(identity, OTHER, sender, identity, reject_header=True)
    print("PASS: unrelated authorized sender cannot impersonate either protected From")
    subprocess.run(["/usr/sbin/sendmail", "-f", "<>", OLD],
                   input=message("Null envelope DSN", OTHER).as_bytes(), check=True)
    assert_delivery("Null envelope DSN", "", OTHER)
    print("PASS: SMTP envelope, From, unrelated sender, null sender, recipient and Reply-To")
else:
    assert mode == "rolled-back"
    submit("Rolled back", OLD, OLD, "rollback-migration")
    assert_delivery("Rolled back", OLD, OLD)
    print("PASS: rollback restores the original envelope and From")
