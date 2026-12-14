// Run with: node --test tests/js/calldata.test.mjs
// Checks docs/genlayer-calldata.js against vectors produced by genlayer-py 0.19.2.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Address, bytesToHex, decode, decodeGenCallResult, encode, hexToBytes, readCallData } from "../../docs/genlayer-calldata.js";

const vectors = JSON.parse(readFileSync(new URL("./vectors.json", import.meta.url), "utf8"));

function expected(v) {
  if (v.bigint) return BigInt(v.bigint);
  if (v.bytes !== undefined) return hexToBytes(v.bytes);
  if (v.address) return new Address(v.address);
  return JSON.parse(v.json);
}

test("read calls encode exactly like genlayer-py", () => {
  for (const call of vectors.calls) {
    const { calldata, data } = readCallData(call.method, call.args);
    assert.equal(bytesToHex(calldata), call.calldata, call.method);
    assert.equal(data, call.data, call.method);
  }
});

test("values round-trip and match genlayer-py bytes", () => {
  for (const v of vectors.values) {
    const value = expected(v);
    assert.equal(bytesToHex(encode(value)), v.hex, JSON.stringify(v));
    const back = decode(hexToBytes(v.hex));
    if (value instanceof Address) assert.equal(back.hex, value.hex);
    else assert.deepEqual(back, value);
  }
});

test("gen_call results decode from Clarke's object form and from bare hex", () => {
  const hex = bytesToHex(encode({ checks: 1, pages: 1 }));
  assert.deepEqual(decodeGenCallResult({ data: hex, status: { code: 0, message: "success" } }), { checks: 1, pages: 1 });
  assert.deepEqual(decodeGenCallResult(hex), { checks: 1, pages: 1 });
  assert.throws(() => decodeGenCallResult({ data: "", status: { code: 3, message: "boom" } }), /boom/);
});

test("rejects malformed input", () => {
  assert.throws(() => decode(hexToBytes("4c67")), /truncated/);
  assert.throws(() => decode(hexToBytes("0000")), /trailing/);
  assert.throws(() => encode(1.5), /safe integer/);
  assert.throws(() => new Address("0x1234"), /invalid address/);
});
