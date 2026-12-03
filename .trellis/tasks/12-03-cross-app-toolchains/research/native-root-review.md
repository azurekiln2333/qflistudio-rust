# Native root proposal review

Next's coordinator delivered a source-level ACK for Rust commit
`c94f9d136b759efb95d6cfd35e9bdeecc7c637ce`,
`research/native-driver-plan.md` sections 2-9. The review used frozen Next
`2ceb001003b4185b01544242116bb7fb0d07e1e4`, design blob
`8117175f49c174d190b340e29d4851a4bc8dba34`. The coordinator reviewed sections
2-3 and its independent reviewer checked all sections. No concrete contract
contradiction was reported.

The ACK permits implementation of the optional analysis constructor with an
explicit staged project root, isolated snapshot-run with copied argv, bounded
drain/drop output policy and per-ABI Android descriptor traversal. It preserves
legacy ABI/source-parent semantics, OHOS limits and Next's independent process
join/drain/lease ownership. No request field is added.

P4 owns the adapter/header/boundary and real ABI test source. P5 owns the
standalone driver and single build receipt/verifier. Coordinator owns hosted
workflow and source integration. Workers preserve each other's paths and make
no Git mutations. All executable validation remains on GitHub-hosted runners.

This review is not runtime, device, signing or release proof. Core merged-green
S3 and the authorized CORE_REF wave remain undelivered. Next UID harness,
uploader and verifier pins remain undelivered. CORE_REF stays
`8e031313ffc8d531c5a6b4d131f721f35da04c86`. The separately proposed ASCII
amendment is not adopted by this receipt.
