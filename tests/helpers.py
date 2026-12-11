"""Small helpers shared by the test modules."""

import re
from dataclasses import dataclass

from fastapi.testclient import TestClient


@dataclass
class SentEmail:
    to: str
    subject: str
    html: str
    text: str


def latest_code(outbox: list[SentEmail]) -> str:
    code_emails = [m for m in outbox if "sign-in code" in m.subject]
    assert code_emails, "no sign-in code was emailed"
    return re.search(r"code is: (\d{6})", code_emails[-1].text).group(1)


def sign_up(
    client: TestClient, username: str = "ada", email_address: str = "ada@example.com"
):
    return client.post(
        "/auth/sign-up",
        data={"username": username, "email": email_address},
        follow_redirects=False,
    )


def submit_code(client: TestClient, code: str):
    return client.post(
        "/auth/sign-in/code", data={"code": code}, follow_redirects=False
    )
