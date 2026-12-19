Check one saved SINK presentation line: two coding octets and base64 data.

![Checks](https://github.com/bde-labs/sink-rr-check/actions/workflows/checks.yml/badge.svg)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)
![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/sink-rr-check sink-rr-check samples/clean.txt
pipx install git+https://github.com/bde-labs/sink-rr-check
python3 -B -m sink_rr_check samples/clean.txt
```

The clean sample prints:

```text
sink 1 1 1
```

The checker validates the two coding octets and base64 padding, then reports the decoded length. It ignores non-alphabet bytes in the data. Input is a single RDATA line, without a leading type word. Parentheses are rejected.

It does not query DNS, fetch URLs, parse ASN.1 or MIME, count embedded records, or validate unused base64 bits. It does not process zone file directives or comments.

## Contributing

Run `bash check` before submitting changes.
