# Changelog

## 2026-12-04

- Route genuine greetings to the greeting response and send uncertain HR questions through policy retrieval. This fixes the probation question being classified as out of scope.
- Add an active, indexed policy catalog with the HR-POL-01 through HR-POL-10 topic map, including IDs found inside a combined manual, so policy count questions do not depend on semantic search.
- Add query rewriting, vector and BM25 keyword fusion, optional Gemini reranking, configurable cutoffs, and request diagnostics.
- Ground answer generation in policy passages and display validated HR-POL citations when the indexed document carries a policy code.
- Improve PDF text layout, section chunks, and FAQ boundaries. Rebuild active PDFs so their chunks carry the correct policy ID.
