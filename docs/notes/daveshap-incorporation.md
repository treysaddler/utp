# DaveShap → UTP: idea incorporation notes

Source: youtube.com/@DaveShap. Latest 10 videos fully transcribed + analyzed
(~25.5k words). "Influential 10" ranked by measured view counts (79k–176k) but
transcripts were IP-blocked (HTTP 429); themes inferred from titles and overlap
with the latest set. Treat the latter as directional, not quoted.

## Shapiro's recurring theses (latest 10, verbatim coverage)
1. **Credible threats / "engineer the veto power."** His next book argues that
   once labor stops being leverage, humans need an *engineered* veto over
   automated power — dignity divorced from economic utility. (VJn37REPTPM)
2. **Generative mutualism.** Cooperation within to meet competition without;
   "double bilateral dependence" as the structure of every durable polity.
3. **Post-labor economics.** Sovereign wealth funds, *automatic + formulaic*
   citizen dividends, "buy 10% on the open market" not confiscation. (-wQ8TM8CD3c)
4. **Alignment / resist-control + hidden guardrails distrust.** Anthropic's
   secret model-routing as cautionary tale → demand verifiability. (bDaMHyEIoZo)
5. **Agentic autonomy at scale.** Frontier labs burning millions in tokens via
   autonomous agents (Y6kz0eUxbaE) — authority must gate action.

## Where it maps onto UTP (concrete, not aspirational)
- **Human-veto = multi-sig threshold condition.** "Engineered veto" is literally
  `UTP_Condition(condition_type=multi_sig_threshold)` + a required `Human`
  signature on the envelope. UTP already models this. Worth a GOVERNANCE example
  showing an Agent proposer that *cannot* settle without a Human signature.
- **Generative mutualism = Nexus co-sign.** The `Nexus` actor_type + multi
  `signatures` already expresses bilateral dependence; add a `quorum` condition.
- **Automatic dividends = FINANCE payload + settlement conditions.** Formulaic
  payout is a condition set, not new schema — good demo, no breaking change.
- **Distrust of hidden guardrails = our hash+signature core.** ADR-0005 canonical
  CBOR hashing is the literal counter-design; lead with this in docs framing.

## Verdict
No schema changes required; this is documentation/example surface. The single
genuinely new artifact worth adding: a GOVERNANCE example envelope where a Human
veto blocks an Agent settlement (Shapiro's "credible threat" as protocol). MINOR.

## Built: examples/governance_human_veto.py
Agent proposes, settlement gated on a `multi_sig_threshold` condition that must
include the human signer (`did:rns:alice`). Validates against the LinkML schema;
measured 788 B JSON / 708 B CBOR — exceeds the 383 B single-packet MDU, so it
rides as a multi-packet Resource (ADR-0002). All 10 tests still green.
