// Read only the public, byte-pinned parser. Lower the registered grammar fragment.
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
const lexicon = new Map(contract.features.map((item, i) => [item.predicate, { ...item, i }]));
const alphabet = new Set(contract.alphabets.lojban_16_monosyllables);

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

function path(node, ...names) {
  for (const name of names) {
    requireFragment(node.children.length === 1 && node.children[0].rule === name,
      `Expected ${name} in ${node.rule}`);
    node = node.children[0];
  }
  return node;
}

function token(node, rule, text = node?.text) {
  return node?.rule === rule && node.text === text && !node.children.length;
}

function literal(node, allowNa) {
  requireFragment(node.rule === "selbri", "Expected predicate AST");
  let sign = 1, syllables = 0;
  if (token(node.children[0], "NA", "na")) {
    requireFragment(allowNa && node.children.length === 2, "Negation outside an isolated literal");
    sign = -1;
    syllables++;
    node = node.children[1];
    requireFragment(node.rule === "selbri", "Unsupported negation scope");
  }
  let unit = path(node, "tanru_unit", "tanru_unit_2");
  let conversion = null;
  if (unit.children[0]?.rule === "SE") {
    requireFragment(unit.children.length === 2 && token(unit.children[0], "SE", "te")
      && unit.children[1].rule === "tanru_unit_2", "Unsupported argument conversion");
    conversion = "te";
    unit = unit.children[1];
    syllables++;
  }
  const word = path(unit, "gismu");
  const entry = lexicon.get(word.text);
  requireFragment(token(word, "gismu") && entry && (entry.conversion ?? null) === conversion,
    "Unknown predicate or wrong argument place");
  return { terms: [[entry.i, sign]], syllables: syllables + entry.syllables };
}

function connect(tail) {
  const parts = tail.children;
  if (parts.length === 1 && parts[0].rule === "gek_sentence") {
    const [leftMarker, left, rightMarker, right] = parts[0].children;
    requireFragment(parts[0].children.length === 4 && leftMarker.rule === "gek" && left?.rule === "subsentence"
      && rightMarker?.rule === "gik" && right?.rule === "subsentence", "Unsupported forethought AST");
    requireFragment(token(path(leftMarker, "GA"), "GA", "ge") && token(path(rightMarker, "GI"), "GI", "gi"),
      "Expected conjunction ge/gi");
    const leftResult = connect(path(left, "sentence", "bridi_tail"));
    const rightResult = connect(path(right, "sentence", "bridi_tail"));
    return { terms: [...leftResult.terms, ...rightResult.terms],
      syllables: leftResult.syllables + rightResult.syllables + 2 };
  }
  requireFragment(parts.length % 2 === 1, "Incomplete tail conjunction");
  const first = literal(parts[0], parts.length === 1);
  for (let i = 1; i < parts.length; i += 2) {
    const connector = parts[i];
    const [head, suffix] = connector.children;
    const negative = token(suffix, "NAI", "nai");
    requireFragment(connector.rule === "gihek" && token(head, "GIhA", "gi'e")
      && (connector.children.length === 1 || (connector.children.length === 2 && negative)),
      "Unsupported tail connective");
    const right = literal(parts[i + 1], false);
    first.terms.push([right.terms[0][0], negative ? -1 : 1]);
    // The apostrophe separates i and e into two syllables. The suffix nai adds one.
    first.syllables += right.syllables + 2 + Number(negative);
  }
  return first;
}

function lower(tree, mode, grounded) {
  requireFragment(tree.rule === "text", "Expected text AST");
  const paragraph = path(tree, "paragraphs", "paragraph");
  if (mode === "code") {
    const number = path(paragraph, "fragment", "quantifier", "number");
    if (!number.children.length || number.children.some((child) => !token(child, "PA") || !alphabet.has(child.text))) {
      throw new Rejected("INVALID_CODE", "Digits must be from the registered PA alphabet");
    }
    return { digits: number.children.map((child) => child.text), syllables: number.children.length };
  }

  const sentence = path(paragraph, "statement", "sentence");
  const [first, last] = sentence.children;
  if (mode === "utterance") {
    requireFragment(sentence.children.length === 2 && first.rule === "terms" && last.rule === "bridi_tail",
      "Expected one explicit subject and a predicate");
    requireFragment(token(path(first, "term", "sumti", "sumti_6", "KOhA"), "KOhA", "ti"), "Wrong subject");
  } else {
    requireFragment(mode === "payload" && sentence.children.length === 1 && first.rule === "bridi_tail",
      "Expected subject-free payload");
    if (!grounded) throw new Rejected("AMBIGUOUS", "Payload has no unique context target");
  }
  const data = connect(last ?? first);
  const signs = Array(8).fill(0);
  for (const [feature, sign] of data.terms) {
    requireFragment(signs[feature] === 0, "Repeated observation");
    signs[feature] = sign;
  }
  return { signs, subject: contract.subject.id, syllables: data.syllables + Number(mode === "utterance") };
}

function parse({ message, mode, grounded = true }) {
  const bytes = Buffer.from(message, "utf8");
  if (!bytes.length || /[^\x20-\x7E]/.test(message)) return { status: "SYNTAX_REJECTED" };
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
    return { status: "OK", ...lower(readTree(message, bytes.length), mode, grounded) };
  } catch (error) {
    if (error instanceof Rejected) return { status: error.status, detail: error.message };
    throw error;
  }
}

const messages = JSON.parse(readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(messages.map(parse)));
