// Run with: node --test tests/js/rules.test.mjs
// The page must normalise URLs exactly like the contract, or lookups miss stored records.
import { test } from "node:test";
import assert from "node:assert/strict";
import { LABELS, TONE, normalizeUrl } from "../../docs/rules.js";

test("normalises like the contract's _normalize_url", () => {
  assert.equal(normalizeUrl("https://EXAMPLE.org/rules#section"), "https://example.org/rules");
  assert.equal(normalizeUrl("  https://flop.network/llms.txt  "), "https://flop.network/llms.txt");
  assert.equal(normalizeUrl("https://Docs.Example.org/Path/Keeps/Case?q=1"), "https://docs.example.org/Path/Keeps/Case?q=1");
  assert.equal(normalizeUrl("https://example.org"), "https://example.org");
});

test("rejects the same URLs the contract rejects", () => {
  for (const url of ["http://example.org/rules", "https://exa mple.org/x", "https://localhost/x",
                     "https://user@example.org/x", "https://example.org/" + "a".repeat(300),
                     "https://.example.org/x", "https://example.org./x", 'https://example.org/"x"', ""]) {
    assert.throws(() => normalizeUrl(url), Error, url);
  }
});

test("every contract answer has a label and a tone", () => {
  const answers = { agents: ["allowed", "forbidden", "mixed", "not_stated"],
                    multiple_accounts: ["allowed", "forbidden", "not_stated"],
                    kyc: ["required", "not_required", "not_stated"] };
  for (const [field, values] of Object.entries(answers)) {
    for (const value of values) {
      assert.ok(LABELS[field].values[value], `${field}.${value} label`);
      assert.ok(TONE[value], `${value} tone`);
    }
  }
});
