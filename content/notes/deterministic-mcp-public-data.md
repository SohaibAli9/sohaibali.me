---
title: Shipping deterministic MCP servers on top of public data
date: 2026-12-16
slug: deterministic-mcp-public-data
tags: [engineering, mcp, data]
summary: Notes from building Fund Tax Check and SBA Deal Check as web tools, CC0 datasets, and stateless remote MCP endpoints.
---

Most useful domain questions do not need an LLM guessing from stale training weights. They need clean source tables, deterministic math, and an interface that both humans and agents can query without scraping.

That is the pattern behind two tools I shipped recently:

- **[Fund Tax Check](https://fundtaxcheck.com)** ([dataset](https://github.com/SohaibAli9/fund-tax-check-data), [MCP](https://github.com/SohaibAli9/fund-tax-check-mcp)): extracts 2025 US government obligation percentages, CA/NY/CT 50% threshold flags, municipal state splits, and AMT percentages across 16 fund issuers (3,227 verified funds), paired with a zero-upload browser-local 1099 workpaper engine.
- **[SBA Deal Check](https://sbadealcheck.com)** ([dataset](https://github.com/SohaibAli9/sba-acquisition-data), [MCP](https://github.com/SohaibAli9/sba-deal-check-mcp)): deterministic SBA 7(a) SOP 50 10 8.1 pre-LOI stress testing and FOIA acquisition lender lookup, published in the Official MCP Registry.

Three practical takeaways from running stateless Streamable HTTP MCP endpoints in production:

1. **Publish the underlying dataset alongside the server.** When an agent or analyst can inspect the raw CSV/JSON under a CC0 or open license, trust goes up immediately.
2. **Keep `/mcp` free of aggressive WAF or bot challenges.** Pointing Cloudflare DNS-only straight at Cloud Run avoided silent 403s on `/.well-known/*` and JSON-RPC POSTs.
3. **Separate extraction from judgment.** Let deterministic code enforce rules (tax thresholds, DSCR math, provenance citations) and keep the model focused on routing and explanation.
