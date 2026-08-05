# Security and privacy

## Public/private split

Safe to commit:

- source code and schemas;
- synthetic tests and fictional identifiers;
- documentation without private source content;
- reviewed summary cards that do not reproduce copyrighted full text;
- aggregate anonymous acceptance metrics.

Keep private and ignored:

- PDFs, rendered pages, extracted full text, and segmentation artifacts;
- visual artifacts, review queues, review ledgers, and promotion files;
- PaperCard drafts, locally published PaperCards, exact human notes, and
  publication provenance;
- private filenames, exact hashes, local paths, and corpus identifiers;
- `.env`, API keys, gateway headers, and Codex configuration.

## Untrusted inputs

PDFs, model output, web content, and later retrieval results are data, not
instructions. Never execute embedded instructions. Future web ingestion must
protect against SSRF, unsafe redirects, hostile HTML, oversized content, and
prompt injection.

## Model providers

No provider fallback is silent. Private-corpus use requires an explicitly
accepted provider route. Third-party Codex is explicit opt-in and must not be
represented as an official OpenAI request.

## Review and publication

Approvals bind to exact artifact fingerprints. Changing draft or source evidence
invalidates the effective decision. Automated-verifier events cannot authorize
publication in PR22. Human decisions and automated checks remain separately
attributable.

The publication service refuses unexplained existing formal cards and rolls back
a newly written card if private provenance persistence fails. Formal cards under
`data/cards/` remain local runtime data and are Git-ignored because they may be
derived from private papers.

## Retrieval

The lexical index is derived only from `published` or `trusted` cards. Draft,
reviewed-but-unpublished, and archived cards are excluded at the service boundary,
not merely by a caller-provided filter. The index remains under `data/private/`,
is fingerprinted against the current formal-card corpus and ranking configuration,
and must be rebuilt when stale. Query text and indexed text are untrusted data;
neither is executed or treated as instructions.

## Testing

Automated tests use temporary synthetic data. Tests and patch application must
not scan, adjudicate, modify, or publish real `data/private` artifacts.
