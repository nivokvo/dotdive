# Verified Fixture

Standalone source demonstrations for a checked local action. The Foundation fixture uses a closed, bounded JSON command and a typed outcome. The optional macOS AppKit fixture uses one own control and a same-label decoy; it is not system-wide input or cross-application automation.

## Reproduce

With `swiftc` and Python 3 available:

```sh
sh ./check.sh
```

On the tested Mac this compiles both programs and reports `contract: 13 passed` and `own AppKit control: 2 passed`. Neither program requires NVKV, browser access, network dependencies or additional Accessibility permission. No real data is read. There is no installed bridge here. SwiftPM has not been validated; the supported reproduction above uses direct compilation.

The stdin fixture reads one canonical, sorted-key, UTF-8 JSON frame ending in a newline and returns one short JSON result. It rejects duplicate keys, unknown operations, extra fields and oversized requests. A result can say `unknown`; do not turn that into an automatic action retry. This sample demonstrates only process-local fixture behavior, not durable delivery or voice latency.
