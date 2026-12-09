# Build Log

- 2026-11-02: Prompt 0 completed. Initialized PROJECT_CONTEXT.md, .gitignore, and BUILD_LOG.md.
- 2026-11-11: Prompt 1 completed. Scaffolded FastAPI backend and Next.js frontend with TanStack Query and shadcn/ui. Verified /api/health and Dashboard. Pytest passing.
- 2026-11-15: Prompt 2 completed. Created database models, Alembic migrations for all 7 tables, Supabase storage helpers, Pydantic schemas, and setup check script.
- 2026-11-19: Prompt 3 completed. Implemented pure intake checks (extension, magic bytes, emptiness, size), document upload API (POST /api/documents), list and detail endpoints (GET /api/documents, GET /api/documents/{id}), /upload page with 3-concurrent file batching, and /documents page with TanStack Query polling. All unit and API tests pass.
- 2026-11-19: Prompt 4 completed. Built document reader (pypdfium2 text layer extraction, fallback to 300 DPI OCR, image preprocessing, line rebuilding, confidence scoring), pipeline runner (timing, preview image generation at 1200px max width, error handling), and background worker (SELECT ... FOR UPDATE SKIP LOCKED queue, ThreadPoolExecutor, heartbeat, 10-minute timeout recovery). All 17 unit tests passing.
- 2026-11-19: Prompt 5 completed. Built GSTIN validation, checksum and OCR repair algorithm (Appendix A), weighted document classifier (Appendix B categories), and rule-based regex extractor (Appendix C). Wired classifier and rules extractor into runner.py saving extracted_fields and financial_year. All 34 pytest unit tests passing.
- 2026-11-19: Prompt 6 completed. Added Claude AI structured outputs extraction (extract_ai.py with AiExtraction schema), merged with rule-based extractor in runner.py (AI values win, rules fill gaps, OCR GSTIN repair, float-to-Decimal conversion, safe fallback when AI unavailable). All 39 pytest tests passing.

- 2026-12-09: Expanded document API test coverage for document details, deletion, field editing, validation, database failures, revalidation failures, and financial-year handling. Full backend test suite passing: 116 tests.
- 2026-12-09: Updated document edit history to return newest edits first. Added and verified edit-history tests, including descending-order validation. Full backend test suite passing: 118 tests.
