// Standalone pinned parser driver; original parse.mjs remains unchanged.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

const [contractPath, htmlPath] = process.argv.slice(2);
const contract = JSON.parse(readFileSync(contractPath, "utf8"));
const pin = contract.parser;
const hash = (bytes) => createHash("sha256").update(bytes).digest("hex");
const html = readFileSync(htmlPath);
if (hash(html) !== pin.html_sha256) throw Error("Playground digest mismatch");
const encoded = html.toString("utf8").match(/const WASM_B64 = "([A-Za-z0-9+\/=]+)";/);
if (!encoded) throw Error("Missing embedded Wasm");
const wasm = Buffer.from(encoded[1], "base64");
if (wasm.length !== pin.wasm_bytes || hash(wasm) !== pin.wasm_sha256) throw Error("Wasm pin mismatch");

const { instance: { exports: parser } } = await WebAssembly.instantiate(wasm);
const names = Array.from({ length: parser.ast_rule_count() }, (_, id) =>
  Buffer.from(parser.memory.buffer, parser.ast_rule_name_ptr(id), parser.ast_rule_name_len(id)).toString("utf8"));
class Rejected extends Error {
  constructor(status, detail) {
    super(detail);
    this.status = status;
  }
}

function requireFragment(condition, detail) {
  if (!condition) throw new Rejected("UNSUPPORTED_FRAGMENT", detail);
}

function readTree(message, bytes) {
  const tape = new Uint32Array(parser.memory.buffer, parser.ast_ptr(), parser.ast_len());
  const stack = [{ rule: "root", start: 0, end: bytes, children: [] }];
  if (!tape.length || tape.length % 2) throw Error("Broken AST event tape");
  for (let i = 0; i < tape.length; i += 2) {
    const code = tape[i], offset = tape[i + 1], rule = names[code >>> 1];
    if (!rule || offset > bytes) throw Error("Invalid AST event");
    if (!(code & 1)) {
      stack.push({ rule, start: offset, children: [] });
      continue;
    }
    const node = stack.pop();
    if (stack.length === 0 || node.rule !== rule || offset < node.start) throw Error("Unbalanced AST tape");
    if (offset === node.start) continue;
    node.end = offset;
    node.text = message.slice(node.start, offset);
    const parent = stack.at(-1), previous = parent.children.at(-1);
    if (node.start < parent.start || (previous && node.start < previous.end)) throw Error("Overlapping AST siblings");
    if (node.children.at(-1)?.end > offset) throw Error("AST child outside parent");
    parent.children.push(node);
  }
  if (stack.length !== 1 || stack[0].children.length !== 1) throw Error("Incomplete AST");
  const tree = stack[0].children[0];
  // Every non-space byte must be witnessed by a nonempty AST leaf.
  const leaves = [];
  function visit(node) {
    if (node.children.length) node.children.forEach(visit);
    else leaves.push(node);
  }
  visit(tree);
  let next = 0;
  for (const leaf of leaves) {
    requireFragment(!/[^ ]/.test(message.slice(next, leaf.start)), "Unrepresented AST bytes");
    next = leaf.end;
  }
  requireFragment(!/[^ ]/.test(message.slice(next)), "Unrepresented suffix");
  return tree;
}

// Restricted terminal grammar; all terminal bytes are witnessed by the actual AST.
function lower(tree, message) {
  requireFragment(tree.rule === "text", "Expected text AST");
  const leaves = [];
  function visit(node) {
    if (node.children.length) node.children.forEach(visit);
    else leaves.push(node);
  }
  visit(tree);
  const words = leaves.flatMap(leaf => leaf.text.trim().split(/ +/));
  requireFragment(words.every(Boolean), "Empty terminal");
  // AST segmentation may hide omitted spaces between adjacent cmavo.
  requireFragment(words.join(" ") === message, "Noncanonical terminal spacing");
  const lex = contract.lexicon;
  let pos = 0;
  const take = () => words[pos++];
  const expect = value => requireFragment(take() === value, "Expected " + value);
  let negated = false;
  if (words[pos] === "na") {
    expect("na"); expect("ku"); negated = true;
  }
  const bindings = new Map(), order = [];
  for (let i = 0; i < 2; i++) {
    const q = take(), variable = take();
    requireFragment(lex.variables.includes(variable) && !bindings.has(variable), "Invalid binder");
    for (const term of lex.restriction) expect(term);
    const domain = lex.domains[take()];
    expect(lex.restriction_end);
    const canonical = domain === "A" ? "x" : domain === "B" ? "y" : null;
    requireFragment(canonical && !order.includes(canonical) &&
      lex.quantifiers[q] === (canonical === "x" ? "forall" : "exists"), "Invalid typed quantifier");
    bindings.set(variable, canonical);
    order.push(canonical);
  }
  expect(lex.prenex_end);
  const left = take(), pred = lex.predicates[take()], right = take();
  requireFragment(pred && bindings.has(left) && bindings.has(right) && left !== right &&
    pos === words.length, "Invalid body or extra tokens");
  return {act:"assert", predicate:pred, direction:bindings.get(left)+bindings.get(right),
    scope:order.join(""), negated};
}

function parse(message) {
  const bytes = Buffer.from(message, "utf8");
  if (!bytes.length || /[^\x20-\x7E]/.test(message) || message.trim() !== message || /  /.test(message)) return { status: "SYNTAX_REJECTED" };
  if (bytes.length > parser.input_cap()) return { status: "RESOURCE_LIMIT" };
  new Uint8Array(parser.memory.buffer, parser.input_ptr(), bytes.length).set(bytes);
  const consumed = parser.parse(bytes.length, pin.start_rule);
  const parseError = parser.parse_error();
  if (parseError) return { status: "RESOURCE_LIMIT", parseError };
  if (consumed <= 0) return { status: "SYNTAX_REJECTED" };
  if (consumed !== bytes.length) return { status: "PARTIAL_CONSUMPTION", consumed };
  const astConsumed = parser.parse_ast(bytes.length, pin.start_rule);
  const astError = parser.parse_error();
  if (parser.ast_truncated()) return { status: "AST_TRUNCATED", astConsumed, astError };
  if (astError) return { status: "RESOURCE_LIMIT", astError };
  if (astConsumed !== bytes.length) return { status: "PARTIAL_CONSUMPTION", astConsumed };
  try {
    return { status: "OK", ...lower(readTree(message, bytes.length), message) };
  } catch (error) {
    if (error instanceof Rejected) return { status: error.status, detail: error.message };
    throw error;
  }
}

const messages = JSON.parse(readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(messages.map(parse)));
