# Filter Witness validation matrix

Generated: 2026-12-27T06:59:02.433565+00:00  
Engines: Chroma 1.5.9, Qdrant 1.21.0  
Scenarios: 61  
Candidates evaluated: 774

## Success criteria

| Criterion | Result |
|---|---|
| Deliberately incorrect translations detected | 30 / 30 |
| Equivalent controls clean (zero false alarms) | 30 / 30 (false alarms: 0) |
| Documented semantics mismatch verified | 1 / 1 |
| Reference model agrees with live engines | True (61 pair checks) |
| Engine / verification errors | 0 |

## Results by category

| Category | Total | Detected | Clean | Missed | False alarms | Errors |
|---|---:|---:|---:|---:|---:|---:|
| control | 30 | 0 | 30 | 0 | 0 | 0 |
| documented | 1 | 1 | 0 | 0 | 0 | 0 |
| incorrect | 30 | 30 | 0 | 0 | 0 | 0 |

## Per-scenario evidence

| ID | Category | Expected | Verdict | Status | Candidates | Difference | Minimal witness |
|---|---|---|---|---|---:|---:|---|
| inc-01-eq-array | incorrect | different | different | detected | 7 | 3 | {"color": ["red"]} (Chroma=False, Qdrant=True) |
| inc-02-in-array | incorrect | different | different | detected | 13 | 8 | {"color": ["red"]} (Chroma=False, Qdrant=True) |
| inc-03-contains-as-match-value | incorrect | different | different | detected | 7 | 1 | {"color": "red"} (Chroma=False, Qdrant=True) |
| inc-04-not-contains-as-not-value | incorrect | different | different | detected | 7 | 1 | {"color": "red"} (Chroma=True, Qdrant=False) |
| inc-05-not-contains-as-match-except | incorrect | different | different | detected | 7 | 4 | {} (Chroma=True, Qdrant=False) |
| inc-06-not-contains-as-not-any | incorrect | different | different | detected | 7 | 1 | {"color": "red"} (Chroma=True, Qdrant=False) |
| inc-07-ne-as-match-except | incorrect | different | different | detected | 7 | 2 | {} (Chroma=True, Qdrant=False) |
| inc-08-ne-as-not-value | incorrect | different | different | detected | 7 | 3 | {"color": ["red"]} (Chroma=True, Qdrant=False) |
| inc-09-nin-as-match-except | incorrect | different | different | detected | 13 | 5 | {} (Chroma=True, Qdrant=False) |
| inc-10-nin-as-not-any | incorrect | different | different | detected | 13 | 8 | {"color": ["red"]} (Chroma=True, Qdrant=False) |
| inc-11-in-as-single-value | incorrect | different | different | detected | 13 | 6 | {"color": "blue"} (Chroma=True, Qdrant=False) |
| inc-12-eq-int-as-match-value | incorrect | different | different | detected | 10 | 4 | {"score": 5.0} (Chroma=True, Qdrant=False) |
| inc-13-in-int-as-match-any | incorrect | different | different | detected | 10 | 4 | {"score": 5.0} (Chroma=True, Qdrant=False) |
| inc-14-bool-eq-as-int-match-value | incorrect | different | different | detected | 16 | 5 | {"flag": 1} (Chroma=False, Qdrant=True) |
| inc-15-bool-eq-array | incorrect | different | different | detected | 7 | 3 | {"flag": [true]} (Chroma=False, Qdrant=True) |
| inc-16-gt-array | incorrect | different | different | detected | 10 | 2 | {"score": [6]} (Chroma=False, Qdrant=True) |
| inc-17-lt-array | incorrect | different | different | detected | 10 | 2 | {"score": [4]} (Chroma=False, Qdrant=True) |
| inc-18-gte-as-gt | incorrect | different | different | detected | 10 | 4 | {"score": 5} (Chroma=True, Qdrant=False) |
| inc-19-lte-as-lt | incorrect | different | different | detected | 10 | 4 | {"score": 5} (Chroma=True, Qdrant=False) |
| inc-20-gt-as-gte | incorrect | different | different | detected | 10 | 6 | {"score": 5} (Chroma=False, Qdrant=True) |
| inc-21-lt-as-lte | incorrect | different | different | detected | 10 | 6 | {"score": 5} (Chroma=False, Qdrant=True) |
| inc-22-gt-as-not-lte-missing | incorrect | different | different | detected | 10 | 2 | {} (Chroma=False, Qdrant=True) |
| inc-23-range-bounded-array | incorrect | different | different | detected | 21 | 10 | {"score": [2]} (Chroma=False, Qdrant=True) |
| inc-24-gt-threshold-shift | incorrect | different | different | detected | 15 | 4 | {"score": 6} (Chroma=True, Qdrant=False) |
| inc-25-bool-and-as-or | incorrect | different | different | detected | 13 | 8 | {"color": "red"} (Chroma=False, Qdrant=True) |
| inc-26-bool-or-as-and | incorrect | different | different | detected | 13 | 8 | {"color": "red"} (Chroma=True, Qdrant=False) |
| inc-27-range-and-as-or | incorrect | different | different | detected | 21 | 18 | {"score": 1} (Chroma=False, Qdrant=True) |
| inc-28-range-or-as-and | incorrect | different | different | detected | 21 | 2 | {"score": 1} (Chroma=True, Qdrant=False) |
| inc-29-multifield-dropped-condition | incorrect | different | different | detected | 49 | 12 | {"color": "red"} (Chroma=False, Qdrant=True) |
| inc-30-multifield-precedence | incorrect | different | different | detected | 61 | 12 | {"b": "y"} (Chroma=False, Qdrant=True) |
| ctl-01-eq-red-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-02-eq-blue-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-03-eq-green-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-04-eq-atlas-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-05-eq-backup-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-06-eq-auth-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-07-eq-bool-true-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-08-eq-bool-false-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-09-eq-product-atlas-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-10-ne-red-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-11-ne-blue-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-12-ne-green-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-13-ne-atlas-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-14-ne-backup-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-15-ne-bool-true-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-16-or-red-blue-should | control | equivalent | equivalent | clean | 13 | 0 |  |
| ctl-17-or-green-atlas-should | control | equivalent | equivalent | clean | 13 | 0 |  |
| ctl-18-or-bool-should | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-19-or-red-blue-any | control | equivalent | equivalent | clean | 13 | 0 |  |
| ctl-20-or-backup-support-any | control | equivalent | equivalent | clean | 13 | 0 |  |
| ctl-21-nor-red-blue | control | equivalent | equivalent | clean | 13 | 0 |  |
| ctl-22-nor-green-atlas | control | equivalent | equivalent | clean | 13 | 0 |  |
| ctl-23-nor-red-green | control | equivalent | equivalent | clean | 13 | 0 |  |
| ctl-24-double-neg-red-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-25-double-neg-blue-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-26-nested-must-blue-identity | control | equivalent | equivalent | clean | 7 | 0 |  |
| ctl-27-multifield-and-identity | control | equivalent | equivalent | clean | 49 | 0 |  |
| ctl-28-multifield-reordered-identity | control | equivalent | equivalent | clean | 49 | 0 |  |
| ctl-29-range-contradiction | control | equivalent | equivalent | clean | 10 | 0 |  |
| ctl-30-tautology-or-complement | control | equivalent | equivalent | clean | 7 | 0 |  |
| doc-01-not-contains-match-except | documented | different | different | detected | 7 | 4 | {} (Chroma=True, Qdrant=False) |
