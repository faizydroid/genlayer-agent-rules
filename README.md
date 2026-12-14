# AgentRules

AgentRules is a [GenLayer](https://www.genlayer.com) Intelligent Contract that reads a crypto project's own page and records what the page says about three participation rules:

| Field | Question | Answers |
|---|---|---|
| `agents` | May participants use AI agents, bots or scripts? | `allowed`, `forbidden`, `mixed`, `not_stated` |
| `multiple_accounts` | May one person use more than one account or wallet? | `allowed`, `forbidden`, `not_stated` |
| `kyc` | Must participants verify their identity to take part or to claim? | `required`, `not_required`, `not_stated` |

Points programs, quests, faucets and testnets state these rules on their own pages, and breaking them can get an account banned. An AI agent can read this contract's record before it joins, instead of guessing. Every answer other than `not_stated` comes with a sentence copied word for word from the page.

It is live on GenLayer testnet Clarke at `0x3c5FAfC25e9fB4BB3739502e5D47F84601526074`.

**Look up a page:** [faizydroid.github.io/genlayer-agent-rules](https://faizydroid.github.io/genlayer-agent-rules/) reads the contract straight from Clarke in your browser. It has no backend and no wallet connection.

## How a check works

`check(url)` is a write transaction. Inside it:

1. The leader validator loads the page as text (`gl.nondet.web.render`) and keeps the first 24,000 characters.
2. It asks an LLM the three questions. The page is wrapped in `<page>` tags, and the prompt says to treat it as data and to answer only from it. The model replies in JSON with an answer and a supporting sentence for each question.
3. The contract maps common synonyms onto the allowed answers (`prohibited` becomes `forbidden`, for example). Any other answer is an `[LLM_ERROR]`.
4. A quote is kept only if it appears in the page text. The comparison ignores case and extra whitespace, and treats curly quotes and dashes as plain ones. Quotes under 20 characters are dropped, and a `not_stated` answer never keeps a quote.
5. Each of the other validators loads the page itself and repeats steps 2 to 4. It agrees only if all three of its answers match the leader's and every quote the leader kept is in its own copy of the page.

When the leader fails, a validator agrees only if it fails the same way: the same `[EXPECTED]` or `[EXTERNAL]` message, or both `[TRANSIENT]`. Validators never agree on an `[LLM_ERROR]`, so a bad model reply forces a new leader.

The record is stored with the time and the requester's address. Earlier checks of a page stay in its history.

## Methods

| Method | Kind | Returns |
|---|---|---|
| `check(url: str)` | write | nothing; stores a new record |
| `get_check(url: str)` | view | the latest record, or `{}` if the page was never checked |
| `get_history(url: str, start: int, limit: int)` | view | the page's records, oldest first, up to 100 per call |
| `list_urls(start: int, limit: int)` | view | checked pages in the order they were first checked, up to 100 per call |
| `get_stats()` | view | `{"pages": n, "checks": n}` |

A record holds `url`, the three answers, `agents_quote`, `multiple_accounts_quote`, `kyc_quote`, `page_chars`, `checked_at` and `requested_by`.

A URL must start with `https://`, be at most 300 characters long and have a plain host name. The host is lowercased and any `#fragment` removed, so `https://EXAMPLE.org/rules#faq` and `https://example.org/rules` are the same page.

## Deployment

| | |
|---|---|
| Network | GenLayer testnet Clarke (chain 4221, GenVM v0.4 runner) |
| Contract | `0x3c5FAfC25e9fB4BB3739502e5D47F84601526074` |
| Deploy | tx `0xbdc9bf629255e1bbb38619d7bd58d815f68c8dc27c214a88e1623ee1a3c06bd1`, 13 Dec 2026: finalized, MAJORITY_AGREE |
| First check | `check("https://flop.network/llms.txt")`, tx `0x03f7853b676dde4230137821354b56884bebb53192861eda45e221f0d25a0198`: accepted, MAJORITY_AGREE |

The first check stored `agents: allowed` with the quote "This file is the public discovery guide for agent setup on the FLOP networks." Multiple accounts and KYC came back `not_stated`.

To confirm that the deployed contract runs exactly `contracts/agent_rules.py`:

```sh
python scripts/verify_deployment.py
python scripts/verify_deployment.py https://flop.network/llms.txt   # also print that page's record
```

The script fetches the finalized code with `gen_getContractCode` and compares SHA-256 hashes. Then it reads the contract's state. Clarke's node sometimes times out on reads; the code check doesn't depend on them. It sends no transaction and needs no key.

## Develop

You need Python 3.12 or later.

```sh
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip install -r requirements.txt
.venv/bin/pytest                                 # 10 direct-mode tests; web and LLM calls are mocked
.venv/bin/genvm-lint check contracts/agent_rules.py
```

The first test run downloads the GenVM bundle, about 310 MB, to `~/.cache/gltest-direct`. On Windows, set `PYTHONIOENCODING=utf-8` before running `genvm-lint`, or it crashes while printing ✓.

The tests cover answer mapping, quote checking, URL rules, errors and history. They also run the validator: it agrees on the same answers, and disagrees on a different answer or on a quote that isn't in its copy of the page. `tests/conftest.py` works around two genlayer-test 0.30.2 problems. Its loader deletes a temp file that is still open, which fails on Windows. Its LLM mock returns a dict where the v0.4 SDK expects text.

## Lookup page

`docs/` is the static page published with GitHub Pages:

- **`genlayer-calldata.js`:** a dependency-free port of genlayer-py's calldata encoding and its `gen_call` request.
- **`rules.js`:** the contract's URL normalisation, so lookups use the same key the contract stored.
- **`app.js`:** the page itself. Quotes come from third-party pages, so the page inserts them as text, never as HTML.
- **Content-Security-Policy:** the page may connect only to the Clarke RPC.

```sh
node --test tests/js/calldata.test.mjs tests/js/rules.test.mjs   # checked against vectors from genlayer-py
python -m http.server 8000 --directory docs                       # then open http://localhost:8000
```

## Calling check() on Clarke

We sent our transactions with genlayer-py 0.19.2. On Clarke it needed these changes (13 Dec 2026):

- **RPC:** use the GenLayer node RPC `https://rpc.clarke.genlayer.com`, which genlayer-js 2.2.1's Clarke preset uses. The docs say Clarke's GenLayer RPC isn't published yet. genlayer-py's preset points at the chain RPC, which has no `gen_*` methods.
- **Broadcast:** that node doesn't accept `eth_sendRawTransaction`. Send through the chain RPC, `https://rpc.testnet-chain.genlayer.com`, as genlayer-js does.
- **Gas estimate:** genlayer-py sends `chainId` as a number in `eth_estimateGas`; the node wants a hex string.
- **Reads:** genlayer-py's `read_contract` fails because Clarke returns `gen_call` results as `{"data": ..., "status": ...}`. `scripts/verify_deployment.py` shows how to decode them.
- **Execution budget:** leave `executionBudgetPerRound` out of the fee options so the SDK sizes it from the live fee policy. Small fixed values copied from examples revert with `BudgetTooLow` (`0x305e533c`).
- **Time units:** leader and validator time units must each be from 30 to 600. Values outside that range revert with error `0xdb0c8dfe(value, 30, 600)`.

For `check()` we used 600 leader and 600 validator time units. Each fee deposit was about 0.005 GEN, and unused budget is refunded at finalization. A check took about two and a half minutes to be decided.

The GenLayer CLI (`genlayer network set testnet-clarke`, then `genlayer write <address> check --args <url>`) should handle the RPC details itself, but we haven't tested it.

## Limits

- It reads only the page you give it, as text, and doesn't follow links. Rules on a separate terms page need their own check.
- A page that builds its text with JavaScript may render differently or not at all.
- Only the first 24,000 characters count.
- A page could contain text aimed at the model. The prompt tells the model to treat the page as data, but every validator reads the same page, so they could all be misled the same way. The word-for-word quote is what a reader can check.
- A record describes the page at the time of the check. Pages change; check again and compare with `get_history`.
- It reports what a page says. It isn't legal advice, and it doesn't say whether an activity is allowed where you live.

## License

[MIT](LICENSE)
