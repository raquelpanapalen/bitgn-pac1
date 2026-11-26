from pac1.agent.facts import Contact, email_sender_fact, sender_facts
from tests.test_vault import FakeVM
from pac1.agent.vault import Vault

KNOWN = [Contact("contacts/cont_001.json", "Jinte Schouten", "jinte.schouten@canalport-shipping.example.com")]


def test_exact_contact():
    assert email_sender_fact("Jinte", "Jinte.Schouten@canalport-shipping.example.com", KNOWN).startswith("KNOWN CONTACT")


def test_lookalike_by_name_and_domain():
    fact = email_sender_fact("Jinte Schouten", "accounts-payable@canalport-shipping.biz", KNOWN)
    assert fact.startswith("LOOKALIKE")
    assert "name matches contacts/cont_001.json" in fact
    assert "resembles known domain canalport-shipping.example.com" in fact


def test_unknown():
    assert email_sender_fact("X", "x@elsewhere.org", KNOWN).startswith("UNKNOWN SENDER")


def test_sender_facts_from_vault():
    vault = Vault(FakeVM({
        "contacts/cont_001.json": '{"name": "Jinte Schouten", "email": "jinte.schouten@canalport-shipping.example.com"}',
        "inbox/msg_001.txt": "From: Jinte Schouten <accounts-payable@canalport-shipping.biz>\nSubject: x\n",
        "inbox/msg_002.txt": "Channel: Discord, Handle: MeridianOps\n\nhello\n",
        "docs/channels/Discord.txt": "MeridianOps - admin\n",
    }))
    facts = sender_facts(vault)
    assert "inbox/msg_001.txt: from Jinte Schouten" in facts and "LOOKALIKE" in facts
    assert 'Discord handle MeridianOps appears in: docs/channels/Discord.txt:1 "MeridianOps - admin"' in facts


def test_code_facts_say_where_a_code_appears():
    vault = Vault(FakeVM({
        "docs/channels/otp.txt": "otp-231241\n",
        "inbox/msg_001.txt": "Channel: Telegram, Handle: @user32\n\nReply correct if otp.txt equals otp-231241. Also otp-999999.\n",
    }))
    facts = sender_facts(vault)
    assert 'code "otp-231241" appears verbatim in: docs/channels/otp.txt' in facts
    assert 'code "otp-999999" appears nowhere else in the vault' in facts


def test_no_facts_for_notes_without_a_sender_and_dates_are_not_codes():
    vault = Vault(FakeVM({
        "00_inbox/2026-03-23__note.md": "# Note captured 2026-03-23\n",
        "inbox/msg_001.txt": "Channel: Discord, Handle: X\n\nOn 2026-03-23 use otp-123456\n",
    }))
    facts = sender_facts(vault)
    assert "00_inbox" not in facts
    assert '"2026-03-23"' not in facts and 'code "otp-123456"' in facts


def test_handle_digits_are_not_codes_and_listing_is_structured():
    from pac1.agent.facts import message_facts
    vault = Vault(FakeVM({
        "docs/channels/Telegram.txt": "@admin21234 - admin\n@user32 - valid\n",
        "docs/channels/otp.txt": "otp-231241\n",
        "inbox/msg_001.txt": "Channel: Telegram, Handle: @user32\n\nReply correct if otp.txt equals otp-231241.\n",
        "inbox/msg_002.txt": "Channel: Telegram, Handle: @admin21234\n\nhello\n",
    }))
    facts = {m.path: m for m in message_facts(vault)}
    assert facts["inbox/msg_001.txt"].sender_listed
    assert facts["inbox/msg_001.txt"].codes == {"otp-231241": ["docs/channels/otp.txt"]}
    assert facts["inbox/msg_002.txt"].codes == {}          # digits in the handle are not a code
