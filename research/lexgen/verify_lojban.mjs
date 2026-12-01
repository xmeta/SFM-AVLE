// Verify the bounded pilot sentences with the pinned public Playground parser.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

const playgroundCommit = "ec895fe922126b76b3e3b97a61b745e8d07c321a";
const htmlSha256 = "9db7d5f528ed2119121530d59fa86ff17beeaf592509b5d924d9f529b86849f7";
const wasmSha256 = "443d3f47799fc1047ec068cee64ffb14a2fa07cf76567614ff43c7c50937c275";
const hash = (bytes) => createHash("sha256").update(bytes).digest("hex");

const [playground, observations] = process.argv.slice(2);
if (!playground || !observations) {
  throw new Error("usage: node verify_lojban.mjs PLAYGROUND_HTML OBSERVATIONS_JSON");
}
const html = readFileSync(playground);
if (hash(html) !== htmlSha256) throw new Error("unexpected Playground HTML SHA-256");
const embedded = html.toString("utf8").match(/const WASM_B64 = "([A-Za-z0-9+\/=]+)";/);
if (!embedded) throw new Error("Wasm payload missing");
const wasm = Buffer.from(embedded[1], "base64");
if (hash(wasm) !== wasmSha256) throw new Error("unexpected parser Wasm SHA-256");
const { instance: { exports: parser } } = await WebAssembly.instantiate(wasm);
const { candidates } = JSON.parse(readFileSync(observations, "utf8"));

const rows = {};
for (const [id, { message }] of Object.entries(candidates["lojban-phrase"].attempts).sort()) {
  const bytes = Buffer.from(message, "utf8");
  if (bytes.length > parser.input_cap()) throw new Error(`${id}: parser input exceeds capacity`);
  new Uint8Array(parser.memory.buffer, parser.input_ptr(), bytes.length).set(bytes);
  const parseEnd = parser.parse(bytes.length, 0);
  const parseError = parser.parse_error();
  const astEnd = parser.parse_ast(bytes.length, 0);
  const astError = parser.parse_error();
  const astTruncated = parser.ast_truncated();
  if (parseEnd !== bytes.length || astEnd !== bytes.length || parseError || astError || astTruncated) {
    throw new Error(`${id}: parser did not complete without errors`);
  }
  rows[id] = { message, utf8_bytes: bytes.length, parse_end: parseEnd, parse_error: parseError,
    ast_end: astEnd, ast_error: astError, ast_truncated: astTruncated };
}
console.log(JSON.stringify({
  playground_commit: playgroundCommit, html_sha256: htmlSha256, wasm_sha256: wasmSha256,
  rule_id: 0, rows,
}, null, 2));
