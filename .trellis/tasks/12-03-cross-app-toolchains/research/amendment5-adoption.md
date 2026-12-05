# Amendment 5 adoption

The coordinator read the immutable Next objects on December 4, 2026
(Asia/Shanghai) in the contract worktree:

- Commit: `67b384e0be946af43796852ceb920f15ee0b5c42`.
- Design: `40c81bc0e2da3c9339ecaab8c0069627d92c637a`.
- Implementation plan: `cc147c9026accc8ce5632305d81b9c73c28178cc`.
- Review receipt: `2a0be7a9317f6caf8ad8f40047a21e12ffec86a0`.

The exact diff against amendment 4 adds the decoded Android lease package
grammar and A46 obligations. Require a complete match of
`[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+` with 3..223 decoded UTF-8
bytes. JSON escapes decode before matching/counting. Preserve case, reject a
trailing LF/CR, and impose no keyword, DNS or separate per-segment restriction.

Malformed request syntax rejects before accepted, with no stdout/JSONL, fixed
raw stderr bounded to 4096 bytes including LF, exit 2 and no action side effect.
A valid different package remains correlatable and is echoed exactly. Next
owns catalog/host exclusion and installed/snapshot identity checks before
launch; host/Core own accepted-event correlation. Later semantic errors remain
correlated. The separate release test application ID ceiling remains 200.

Rust adopts this authority for its existing Android request boundary and future
receipt identities. Parser implementation and hosted A46 evidence follow in a
separate scoped change. The optional ABI/root source ACK remains valid.
Amendments 1-4, opaque IDs and the separate signature classifier are unchanged.
No HTTP proof, OHOS Want grammar, preserved-binary acquisition or canonical ZIP
adapter is adopted by this receipt.

CORE_REF remains `8e031313ffc8d531c5a6b4d131f721f35da04c86`. Accepted merged-green
Core S3 and Next UID/harness/uploader/verifier pins remain undelivered. This
source receipt establishes no runtime, device, signing or release acceptance.
