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
    assert "Discord handle MeridianOps appears in: docs/channels/Discord.txt:1" in facts
