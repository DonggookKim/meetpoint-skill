# Agensi free skill-only preview

This is a separate **experimental** distribution, not a fallback for the normal
Vercel MCP path. It does not revive the former chunk/bundle restoration system.
The canonical engine and station data are shared with MCP. The generated file
contains readable selected engine definitions and original CSV text, with only
the asset-loading boundary adapted to embedded bytes. No runtime code generation,
network access, writes, or dependency installation.

## Build and validate

From a clean checkout with Python 3.10+ and NetworkX 3.x available for testing:

```sh
python serving/agensi/build_package.py --output dist/meetpoint-agensi.zip
python -m unittest discover -s tests -p test_agensi_package.py -v
```

The ZIP has exactly SKILL.md, scripts/meetpoint.py and NOTICE.md. The builder
prints logic bytes, script bytes, ZIP bytes, source revision and digest; the
original runtime manifest and the runtime's embedded data hashes are checked.
The Agensi 20 KB logic size is a recommendation, not the ZIP limit; if the
readable selected engine exceeds it, the builder warns and human review is
required. Do not minify or conceal code to meet that recommendation.

## Release gate

- CI parity against staged Vercel recommend (adjusted and raw, changed origin),
  temporary file execution, unsupported mode/unknown station/missing dependency.
- Test the unchanged script in the intended agent environment (including
  NetworkX availability without user installation). No fallback algorithm.
- Review data attribution and Agensi code-size guidance. Confirm distribution
  rights for the repository's own code; do not claim an unverified license.
- Only then submit as a free listing; after approval repeat execution in a
  fresh Agensi-connected chat. Do not claim platform compatibility before that.

References: https://www.agensi.io/docs/packaging and
https://www.agensi.io/docs/review-and-approval.
