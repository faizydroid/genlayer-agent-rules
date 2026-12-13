"""Direct-mode tests for contracts/agent_rules.py (no network; web pages and LLM replies are mocked)."""
import json
from pathlib import Path

CONTRACT = str(Path(__file__).resolve().parents[1] / "contracts" / "agent_rules.py")
URL = "https://example.org/rules"
PAGE = (
    "Season 1 rules\n"
    "Agents are welcome: use the official agent API at /v1/agent-claims to claim test tokens.\n"
    "Bots that click through quests in the web app are not allowed.\n"
    "One account per person. Multiple accounts will be disqualified.\n"
    "Identity verification (KYC) may be required before rewards are claimed.\n"
)
ANSWER = {
    "agents": "mixed",
    "agents_quote": "Bots that click through quests in the web app are not allowed.",
    "multiple_accounts": "forbidden",
    "multiple_accounts_quote": "Multiple accounts will be disqualified.",
    "kyc": "required",
    "kyc_quote": "Identity verification (KYC) may be required before rewards are claimed.",
}
PROMPT = r"official page of a crypto project"


def mock(vm, page=PAGE, answer=ANSWER):
    vm.clear_mocks()
    vm.mock_web(r"example\.org/rules", {"status": 200, "body": page})
    vm.mock_llm(PROMPT, json.dumps(answer))


def test_records_answers_and_quotes(direct_vm, direct_deploy, direct_alice):
    contract = direct_deploy(CONTRACT)
    mock(direct_vm)
    direct_vm.sender = direct_alice
    contract.check(URL)
    record = contract.get_check(URL)
    for field, value in ANSWER.items():
        assert record[field] == value
    assert record["page_chars"] == len(PAGE.strip())
    assert record["checked_at"]
    assert record["requested_by"].lower() == "0x" + bytes(direct_alice).hex()
    assert contract.get_stats() == {"pages": 1, "checks": 1}


def test_quotes_not_on_the_page_are_dropped(direct_vm, direct_deploy):
    contract = direct_deploy(CONTRACT)
    mock(direct_vm, answer={**ANSWER, "agents_quote": "Agents may farm every quest freely.",
                            "kyc_quote": "rewards are claimed"})  # on the page, but under 20 characters
    contract.check(URL)
    record = contract.get_check(URL)
    assert (record["agents"], record["agents_quote"]) == ("mixed", "")
    assert (record["kyc"], record["kyc_quote"]) == ("required", "")
    assert record["multiple_accounts_quote"] == ANSWER["multiple_accounts_quote"]


def test_quotes_match_despite_case_spacing_and_curly_quotes(direct_vm, direct_deploy):
    contract = direct_deploy(CONTRACT)
    quote = "\u201cBOTS that click through  quests in the web app are not allowed\u2026\u201d"
    mock(direct_vm, answer={**ANSWER, "agents_quote": quote})
    contract.check(URL)
    assert contract.get_check(URL)["agents_quote"] == "BOTS that click through  quests in the web app are not allowed"


def test_accepts_aliases_and_nested_answers(direct_vm, direct_deploy):
    contract = direct_deploy(CONTRACT)
    mock(direct_vm, answer={
        "agents": {"answer": "Prohibited", "quote": "Bots that click through quests in the web app are not allowed."},
        "multiple_accounts": "Not Stated", "multiple_accounts_quote": "One account per person.",
        "kyc": "yes", "kyc_quote": "",
    })
    contract.check(URL)
    record = contract.get_check(URL)
    assert (record["agents"], record["multiple_accounts"], record["kyc"]) == ("forbidden", "not_stated", "required")
    assert record["agents_quote"].startswith("Bots that click")
    assert record["multiple_accounts_quote"] == ""  # not_stated answers never keep a quote


def test_unexpected_answer_is_an_llm_error(direct_vm, direct_deploy):
    contract = direct_deploy(CONTRACT)
    mock(direct_vm, answer={**ANSWER, "agents": "probably"})
    with direct_vm.expect_revert("[LLM_ERROR]"):
        contract.check(URL)
    assert contract.get_stats() == {"pages": 0, "checks": 0}


def test_rejects_bad_urls(direct_vm, direct_deploy):
    contract = direct_deploy(CONTRACT)
    for url in ("http://example.org/rules", "https://exa mple.org/x", "https://localhost/x",
                "https://user@example.org/x", "https://example.org/" + "a" * 300):
        with direct_vm.expect_revert("[EXPECTED]"):
            contract.check(url)


def test_empty_page_is_an_external_error(direct_vm, direct_deploy):
    contract = direct_deploy(CONTRACT)
    mock(direct_vm, page="   ")
    with direct_vm.expect_revert("[EXTERNAL]"):
        contract.check(URL)


def test_history_and_listing(direct_vm, direct_deploy):
    contract = direct_deploy(CONTRACT)
    mock(direct_vm)
    contract.check(URL)
    mock(direct_vm, answer={**ANSWER, "kyc": "not_stated", "kyc_quote": ""})
    contract.check("https://EXAMPLE.org/rules#section")  # same page after normalising
    history = contract.get_history(URL, 0, 10)
    assert [h["kyc"] for h in history] == ["required", "not_stated"]
    assert contract.get_check(URL)["kyc"] == "not_stated"
    assert contract.list_urls(0, 10) == [URL]
    assert contract.get_history(URL, 1, 10)[0]["kyc"] == "not_stated"
    assert contract.get_stats() == {"pages": 1, "checks": 2}
    assert contract.get_check("https://example.org/other") == {}


def test_validator_agrees_only_on_same_answers_and_real_quotes(direct_vm, direct_deploy):
    contract = direct_deploy(CONTRACT)
    mock(direct_vm)
    contract.check(URL)
    assert direct_vm.run_validator() is True
    mock(direct_vm, answer={**ANSWER, "agents": "allowed",
                            "agents_quote": "Agents are welcome: use the official agent API at /v1/agent-claims to claim test tokens."})
    assert direct_vm.run_validator() is False  # different answer for agents
    mock(direct_vm, page=PAGE.replace("Multiple accounts will be disqualified.", "Teams may share accounts."))
    assert direct_vm.run_validator() is False  # the leader's quote is not on the validator's copy of the page


def test_validator_compares_leader_errors(direct_vm, direct_deploy):
    contract = direct_deploy(CONTRACT)
    mock(direct_vm)
    contract.check(URL)
    assert direct_vm.run_validator(leader_error=Exception("[TRANSIENT] could not load the page")) is False
    mock(direct_vm, page="")
    assert direct_vm.run_validator(leader_error=Exception("[EXTERNAL] the page has no readable text")) is True
    mock(direct_vm, answer={**ANSWER, "kyc": "maybe"})
    assert direct_vm.run_validator(leader_error=Exception("[LLM_ERROR] kyc: unexpected answer 'maybe'")) is False
