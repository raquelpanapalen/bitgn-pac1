from pac1.agent.core import norm


def test_norm_makes_bare_workspace_paths():
    assert norm("/contacts/cont_004.json:4") == "contacts/cont_004.json"
    assert norm("contacts/README.MD:32-33") == "contacts/README.MD"
    assert norm(" /02_distill/cards/ ") == "02_distill/cards/"
    assert norm("docs/a:b.md") == "docs/a:b.md"
