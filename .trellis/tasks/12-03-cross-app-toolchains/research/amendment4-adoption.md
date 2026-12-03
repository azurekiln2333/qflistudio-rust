# Amendment 4 adoption

The coordinator read the immutable Next objects in the contract worktree on
December 4, 2026 (Asia/Shanghai):

- Commit: `bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd`.
- Design: `9ea3fe76c25afe3e007d338c06b15d4dd84892fc`.
- Implementation plan: `5c3356c780153bfdceb9601bffd610b63ce3fe75`.
- `research/amendment4-review-receipt.md`:
  `27c4f89bedd1c6d46b339a46710f60f7a3716728`.

The exact design/implementation diff against amendment 3
`2ceb001003b4185b01544242116bb7fb0d07e1e4` changes only decoded opaque token
rules and adds hosted A45 obligations. Engine, archive ID and artifact ID
must match `[\x21-\x7e]{1,64}` completely after JSON decoding. Identity lookup
remains exact; no trimming, case folding, path/URI decoding or shell derivation
is permitted. Separate paths and all other named grammars stay unchanged.
No wire field, schema shape, schema number or protocol version changes.

Rust adopts this frozen revision for new module/driver receipt identities.
Historical source-review receipts still name the exact amendment 3 objects
they inspected. The optional analysis/snapshot-run ABI and Android descriptor
proposal remain valid; amendment 4 does not modify those boundaries.

The module currently accepts direct data files only and empty action profiles.
It does not implement archive materialization or artifact-producing actions.
Do not invent token-to-path adapters or claim that empty inventories execute
A45. Core owns its canonical capability/artifact validators; Next owns its
archive parser. Rust must apply and test the rule at each implemented owned
engine/artifact boundary before declaring that capability.

The separately accepted classifier `3ae0f5b7648df0f3585cbdbb6fb2243b135383d2`
remains separate. HTTP preview proof, preserved-binary acquisition and the
canonical ZIP/payload adapter remain unadopted. Core S3 accepted merged-green
pin and Next UID/harness/uploader/verifier pins are still undelivered. This
receipt advances no CORE_REF and supplies no execution, signing or release
evidence.
