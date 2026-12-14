// What the page needs to know about AgentRules records. Mirrors contracts/agent_rules.py.

export const MAX_URL_CHARS = 300;

export const LABELS = {
  agents: {
    title: "Bots and AI agents",
    values: { allowed: "Allowed", forbidden: "Forbidden", mixed: "Some allowed, some forbidden", not_stated: "Not stated" },
  },
  multiple_accounts: {
    title: "More than one account per person",
    values: { allowed: "Allowed", forbidden: "Forbidden", not_stated: "Not stated" },
  },
  kyc: {
    title: "Identity check (KYC)",
    values: { required: "Required", not_required: "Not required", not_stated: "Not stated" },
  },
};

export const TONE = { allowed: "good", not_required: "good", forbidden: "bad", required: "warn", mixed: "warn", not_stated: "none" };

// The same rules as the contract's _normalize_url, so a lookup uses the key the contract stored.
export function normalizeUrl(input) {
  let url = String(input ?? "").trim();
  if (url.length > MAX_URL_CHARS) throw new Error(`The URL is longer than ${MAX_URL_CHARS} characters.`);
  if (!url.startsWith("https://")) throw new Error("The URL must start with https://");
  if (/[\s"<>\\]/u.test(url)) throw new Error("The URL contains spaces or quote characters.");
  url = url.split("#")[0];
  const rest = url.slice("https://".length);
  const slash = rest.indexOf("/");
  const host = slash === -1 ? rest : rest.slice(0, slash);
  const path = slash === -1 ? "" : rest.slice(slash);
  if (host.includes("@") || !host.includes(".") || host.startsWith(".") || host.endsWith(".")) {
    throw new Error("The URL needs a plain host name.");
  }
  return "https://" + host.toLowerCase() + path;
}
