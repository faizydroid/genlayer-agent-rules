"""Check that the AgentRules contract on GenLayer testnet Clarke runs the code in this repo, and read it.

Usage (Python 3.12 and `pip install -r requirements.txt`):
  python scripts/verify_deployment.py          compare the on-chain code with contracts/agent_rules.py
  python scripts/verify_deployment.py <url>    also print the latest check of <url>

Read-only: it sends no transaction and needs no key.
Exit status: 0 the code matches, 1 it differs, 2 the check couldn't run. Reading the contract's state comes
after the code check and is best effort: Clarke's node sometimes times out on reads.
"""
from __future__ import annotations

import base64
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from genlayer_py.abi import calldata
from genlayer_py.abi.transactions import serialize
from genlayer_py.contracts.utils import make_calldata_object

ROOT = Path(__file__).resolve().parents[1]
RPC = "https://rpc.clarke.genlayer.com"
CHAIN_ID = 4221
GENESIS = "0x17d89764d4f4f963158fc4c5e8f2cb670c2837740b35f37081c12860c3df97e4"
READER = "0x" + "00" * 19 + "01"  # view calls work from any address
RETRYABLE = ("failed to get fee inputs",)  # passing node errors seen on Clarke


class RpcError(Exception):
    pass


def rpc(method: str, params: list, attempts: int = 3, timeout: float = 30):
    """One JSON-RPC call, retrying timeouts, network errors and known passing node errors."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json",
                                                              "User-Agent": "agent-rules-verify/0.1"})
    problem = ""
    for attempt in range(attempts):
        if attempt:
            time.sleep(5 * attempt)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                reply = json.loads(response.read(20_000_000).decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            problem = f"{type(error).__name__}: {error}"
            continue
        error = reply.get("error")
        if not error:
            return reply["result"]
        problem = str(error.get("message", error))[:300]
        if not any(text in problem for text in RETRYABLE):
            break
    raise RpcError(f"{method}: {problem}")


def read(address: str, method: str, args: list):
    """Call a view method. Clarke answers gen_call with {"data": hex, "status": {...}}, not a bare hex string."""
    data = serialize([calldata.encode(make_calldata_object(method=method, args=args, kwargs=None)), b"\x00"])
    result = rpc("gen_call", [{"type": "read", "to": address, "from": READER, "data": data,
                               "transaction_hash_variant": "latest-nonfinal"}])
    if isinstance(result, dict):
        status = result.get("status") or {}
        if status.get("code", 0) != 0:
            raise RpcError(f"{method}: {status.get('message')}: {str(result.get('stderr'))[:300]}")
        result = result.get("data", "")
    return calldata.decode(bytes.fromhex(str(result).removeprefix("0x")))


def check_code(deployment: dict) -> bool:
    chain_id = int(rpc("eth_chainId", []), 16)
    genesis = rpc("eth_getBlockByNumber", ["0x0", False])["hash"]
    if chain_id != CHAIN_ID or genesis != GENESIS:
        raise RpcError(f"{RPC} is not Clarke: chain {chain_id}, genesis {genesis}")
    address = deployment["address"]
    local = (ROOT / "contracts" / deployment["contract"]).read_bytes()
    onchain = base64.b64decode(rpc("gen_getContractCode", [{"address": address, "status": "finalized"}]))
    print(f"contract {address} on Clarke (chain {chain_id})")
    print(f"  finalized on-chain code: {len(onchain)} bytes, sha256 {hashlib.sha256(onchain).hexdigest()}")
    print(f"  contracts/{deployment['contract']}: {len(local)} bytes, sha256 {hashlib.sha256(local).hexdigest()}")
    print(f"  deployments.json records sha256 {deployment['code_sha256']}")
    if onchain == local:
        print("MATCH: the deployed contract runs exactly this file")
        return True
    if onchain.replace(b"\r\n", b"\n") == local.replace(b"\r\n", b"\n"):
        print("MISMATCH: only line endings differ; check the file out with LF (see .gitattributes)")
    else:
        print("MISMATCH: the deployed code is not this file")
    return False


def main(argv: list) -> int:
    deployments = json.loads((ROOT / "deployments.json").read_text(encoding="utf-8"))
    deployment = [d for d in deployments if d["network"] == "testnet-clarke"][-1]
    try:
        if not check_code(deployment):
            return 1
    except RpcError as error:
        print(f"Couldn't check the code: {error}")
        return 2
    try:
        print("stats:", json.dumps(read(deployment["address"], "get_stats", [])))
        if argv:
            print(json.dumps(read(deployment["address"], "get_check", [argv[0]]), indent=2, default=str))
    except RpcError as error:
        print(f"Couldn't read the contract's state right now ({error}). The code check above doesn't depend on it.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
