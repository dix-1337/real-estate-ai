import asyncio
import threading
import warnings
from contextlib import suppress
from getpass import GetPassWarning
from types import SimpleNamespace
from uuid import uuid4

import pytest

from real_estate_ai.modules.identity import cli, security
from real_estate_ai.modules.identity.public import (
    Actor,
    IdentityError,
    require_owned_or_assigned,
    require_role,
)


def test_password_policy_and_canonical_email():
    assert security.new_password("  cafe\u0301 rooftop trees  ") == "  café rooftop trees  "
    assert len(security.new_password("🌱" * 128)) == 128
    for invalid in ("🌱" * 14, "🌱" * 129, "synthetic rooftop trees\ud800"):
        with pytest.raises(ValueError):
            security.new_password(invalid)
    common = next(password for password in security.blocklist() if 15 <= len(password) <= 128)
    with pytest.raises(ValueError):
        security.new_password(common)
    assert security.canonical_email("  U.ser+tag@BÜCHER.example.com ") == (
        "u.ser+tag@xn--bcher-kva.example.com"
    )
    for invalid in ("a..b@example.com", "юзер@example.com", "user@example.com\nsubject:"):
        with pytest.raises(ValueError):
            security.canonical_email(invalid)


@pytest.mark.parametrize("warning_prompt", [1, 2])
def test_admin_cli_stops_before_echoed_password_input(monkeypatch, capsys, warning_prompt):
    prompts = []
    echoed = []
    changes = []

    def prompt(message):
        prompts.append(message)
        if len(prompts) == warning_prompt:
            warnings.warn("Can not control echo on the terminal.", GetPassWarning, stacklevel=2)
            echoed.append(message)
        return "synthetic rooftop snowcap"

    async def create_admin(*args):
        changes.append(args)
        return True

    monkeypatch.setattr(
        cli,
        "sys",
        SimpleNamespace(
            platform="linux",
            argv=["cli"],
            stdin=SimpleNamespace(isatty=lambda: True),
            stderr=cli.sys.stderr,
        ),
    )
    monkeypatch.setattr(cli, "sync_directory", lambda path: None)
    monkeypatch.setattr(cli, "input", lambda message: "first-admin@example.com", raising=False)
    monkeypatch.setattr(cli, "getpass", prompt)
    monkeypatch.setattr(cli, "run", create_admin)

    assert cli.main() == 2
    assert len(prompts) == warning_prompt
    assert not echoed and not changes
    assert "hidden password input" in capsys.readouterr().err.lower()


@pytest.mark.parametrize("confirmation", ["", "no", "yesterday"])
def test_admin_cli_requires_explicit_consent(monkeypatch, confirmation):
    answers = iter(["first-admin@example.com", confirmation])
    changes = []

    async def create_admin(*args):
        changes.append(args)
        return True

    monkeypatch.setattr(
        cli,
        "sys",
        SimpleNamespace(
            platform="linux",
            argv=["cli"],
            stdin=SimpleNamespace(isatty=lambda: True),
            stderr=cli.sys.stderr,
        ),
    )
    monkeypatch.setattr(cli, "sync_directory", lambda path: None)
    monkeypatch.setattr(cli, "input", lambda message: next(answers), raising=False)
    monkeypatch.setattr(cli, "getpass", lambda prompt: "synthetic rooftop snowcap")
    monkeypatch.setattr(cli, "run", create_admin)

    assert cli.main() == 2
    assert not changes


def test_random_token_encoding_and_default_deny():
    value = bytes(range(32))
    encoded = security.encode_token(value)
    assert len(encoded) == 43
    assert security.decode_token(encoded) == value
    assert security.decode_token(encoded + "=") is None
    assert security.decode_token("ю" * 43) is None
    guest = Actor("guest", uuid4(), uuid4())
    agent = Actor("account", uuid4(), uuid4(), "agent", 1)
    for check in (
        lambda: require_role(guest, "client"),
        lambda: require_role(agent),
        lambda: require_owned_or_assigned(agent, "agent", uuid4()),
        lambda: require_owned_or_assigned(agent, "admin", agent.id),
    ):
        with pytest.raises(IdentityError, match="ACCESS_DENIED"):
            check()
    require_owned_or_assigned(agent, "agent", agent.id)


def test_kdf_admission_keeps_cancelled_request_slot_until_thread_finishes(monkeypatch):
    finish = threading.Event()
    entered = threading.Event()
    calls = []

    def verify(*args, **kwargs):
        calls.append(None)
        if len(calls) == 2:
            entered.set()
        if not finish.wait(5):
            raise TimeoutError("Test did not release KDF")
        return False, None

    monkeypatch.setattr(security, "_verify", verify)

    async def run():
        passwords = security.PasswordVerifier()
        await passwords.start()
        requests = [asyncio.create_task(passwords.verify(None, "synthetic")) for _ in range(10)]
        try:
            assert await asyncio.to_thread(entered.wait, 2)
            assert len(calls) == 2
            requests[0].cancel()
            with suppress(asyncio.CancelledError):
                await requests[0]
            with pytest.raises(security.KdfBusy):
                await passwords.verify(None, "synthetic")
        finally:
            finish.set()
            await asyncio.gather(*requests, return_exceptions=True)

    asyncio.run(run())
