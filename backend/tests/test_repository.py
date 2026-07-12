def test_loads_15_tickets(repo):
    assert len(repo.get_tickets()) == 15


def test_billing_history_has_4_months(repo):
    rows = repo.get_billing_history("C001")
    assert len(rows) == 4
    assert [r.month for r in rows] == sorted(r.month for r in rows)


def test_unknown_customer_profile_is_none(repo):
    assert repo.get_customer_profile("C999") is None


def test_network_fixes_loaded(repo):
    fixes = repo.get_network_fixes()
    assert len(fixes) >= 8
    assert all(f.issue_keyword and f.fix_step for f in fixes)
