# WordNet domain discovery audit

Run `python research/tavi/concepts/wordnet_audit.py /path/to/dict > candidates.json` with Python 3.11+ and the unmodified [English dictionary files](https://github.com/moos/wordnet-db/tree/9e5cbc56523450c50d6655c8ba47bcb9fabf7935/dict). The tool reads local files only. Check both SHA-256 values in the result before comparing runs.

| File | SHA-256 |
|---|---|
| data.noun | 2cad22fe43461ee7ae61a564ae6a518c57445c8597e53542caddb5c26a6a5d94 |
| data.verb | eb1cf196dab6e1b815a1c86fa20c909fb7413b2f34250d7fe60a0fb35ef59e03 |

Read [Princeton data records](https://wordnet.princeton.edu/documentation/wndb5wn) separately by part of speech. Use hypernym and instance hypernym pointers (@ and @i). Keep all parents. A root has no parent, and depth is the shortest path to any root. Select depths zero and one. Keep synsets distinct by file and offset. Cycles and missing targets abort extraction.

| Inventory | Synsets | Multiple parents | Roots | Depth one | Labels shared across selected synsets |
|---|---:|---:|---:|---:|---:|
| Nouns | 82,192 | 2,214 | 1 | 3 | 0 |
| Verbs | 13,789 | 33 | 566 | 3,312 | 1,426 |

A shared label is a distinct case-folded lemma found in at least two selected synsets of the same part of speech. Such overlap may indicate polysemy. Distinct spellings can still be near synonyms. No automatic merging is warranted.

The noun sample consists of entity, physical_entity, abstraction and thing as first lemmas. The same cutoff returns 3,878 verb senses, so pooling would strongly favor verbs. Compare candidates within each inventory. English lexicalization and uneven hierarchy depth limit transfer across languages. Adjectives, adverbs, quantifier scope and explicit unknown truth values are outside this extraction. These are development candidates only. Do not score on the discovery inventory or infer logical primitives or Tavi root assignments from depth alone.
