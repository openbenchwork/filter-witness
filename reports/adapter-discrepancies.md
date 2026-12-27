# Filter Witness adapter discrepancy report

Generated: 2026-12-27T06:59:04.897165+00:00

Adapter versions:

- `llama-index-vector-stores-chroma==0.7.0`
- `llama-index-vector-stores-qdrant==0.11.0`
- `llama-index-core==0.14.26`
- `chromadb==1.5.9`
- `qdrant-client==1.21.0`

## Summary

| Metric | Value |
|---|---:|
| MetadataFilters cases | 19 |
| Both translators returned filters | 15 |
| Silent semantic discrepancies | 15 |
| Compatible (no witness) | 0 |
| Capability gaps (one/both translators unsupported) | 4 |
| Engine / verification errors | 0 |
| Witnesses verified in both engines | 15 |

## Outcomes

| Case | Outcome | Minimal witness (Chroma / Qdrant) | Source error | Destination error |
|---|---|---|---|---|
| adapter-01-eq-str | different | {"color": ["red"]} (False/True) |  |  |
| adapter-02-ne-str | different | {} (True/False) |  |  |
| adapter-03-in-str-list | different | {"color": ["red"]} (False/True) |  |  |
| adapter-04-nin-str-list | different | {} (True/False) |  |  |
| adapter-05-gt-int | different | {"score": [6]} (False/True) |  |  |
| adapter-06-gte-int | different | {"score": [5]} (False/True) |  |  |
| adapter-07-lt-int | different | {"score": [4]} (False/True) |  |  |
| adapter-08-lte-int | different | {"score": [4]} (False/True) |  |  |
| adapter-09-eq-int | different | {"score": 5.0} (True/False) |  |  |
| adapter-10-eq-float | different | {"score": [5.0]} (False/True) |  |  |
| adapter-11-gt-float | different | {"rating": [5.5]} (False/True) |  |  |
| adapter-12-in-int-list | different | {"score": 5.0} (True/False) |  |  |
| adapter-13-and-two-eq | different | {"color": "red", "tenant": ["a"]} (False/True) |  |  |
| adapter-14-or-two-eq | different | {"tenant": ["a"]} (False/True) |  |  |
| adapter-15-nested-and-or | different | {"color": "red", "tenant": ["a"]} (False/True) |  |  |
| adapter-16-is-empty | chroma_unsupported |  | ValueError: Filter operator FilterOperator.IS_EMPTY not supported |  |
| adapter-17-contains | both_unsupported |  | ValueError: Filter operator FilterOperator.CONTAINS not supported | NotImplementedError: Filter operator FilterOperator.CONTAINS is not supported by Qdrant vector store. Supported operator... |
| adapter-18-not-condition | chroma_unsupported |  | ValueError: Filter condition FilterCondition.NOT not supported |  |
| adapter-19-text-match | chroma_unsupported |  | ValueError: Filter operator FilterOperator.TEXT_MATCH not supported |  |
