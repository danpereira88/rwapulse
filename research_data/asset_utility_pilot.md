# Tokenized asset utility — first reproducible observation

Research date 2026-12-10. Public data only. This is a reserve-level pilot, not a corporate market sizing or an inference of borrower identity.

## Provenance
- Ethereum mainnet Aave Horizon pool 0xAe05Cd22df81871bc7cC2a04BeCfb516bFe332C8; block 26600546, hash 5bd0935665f67ac2b1fd51ffab12a844ebe194f6f56029d7885f49b63b5697fd; 2026-12-10 14:58:11 UTC.
- All 13 listed reserves read; no failed reserve reads. Six automated unit tests passed. https://github.com/danpereira88/rwapulse/actions/runs/48576942123
- Original CSVs and metadata: https://github.com/danpereira88/rwapulse/actions/runs/48576942123/artifacts/16419227730
- Permanent rounded reserve observations: research_data/horizon_2026-12-10.csv. Protocol oracle valuation, not independently verified NAV. Classifications are research annotations.
- Protocol scope and permissioning: https://aave.com/docs/aave-v3/horizon
- Existing November asset inventory: site/data/page-overview.json and site/data/page-reference.json. Do not divide December deposits by November balances to claim exact utilization; require synchronized same-token supply, bridge/inventory adjustments and compatible NAV.

## Findings
Collateral-enabled reserves: USD158.351m supplied. Total debt USD120.115m. RLUSD debt USD104.714m (87.18% of observed debt); RLUSD reserve cash USD43.418m at this block. Reserve cash is not committed funding nor a quote for a specific borrower. GHO and USDC account for remaining debt. Do not add supply and debt as market size. RWA deposits are not automatically pledged; no collateral-to-debt attribution without position/configuration analysis.

JAAA USD79.592m, mGLOBAL USD49.681m, HINC USD10.058m, mWIN USD6.503m, USTB USD6.840m, USCC USD4.427m, VBILL USD1.25m, USYC USD114.65, JTRSY USD157.58, ACRED zero. Treasury/repo-oriented subset (USTB, VBILL, USYC, JTRSY) USD8.090m or 5.11% of collateral-enabled supply. JAAA and mGLOBAL together ~81.6%. mGLOBAL base LTV is only 5 bps and liquidation threshold 10 bps at this block; e-mode, isolation, existing positions and configuration history not examined. Its large balance is not evidence of usable credit. Other products' base LTVs likewise do not establish account-specific capacity. Most supplied value is credit/fixed-income-oriented, consistent with but not proof of leveraged investment demand. No evidence of nonfinancial corporate working capital use.

5000-block event sample 2026-12-09 22:15:11 UTC to 2026-12-10 14:58:11 UTC; 11 observed logs for Supply/Borrow/Repay/Withdraw; no reported failed ranges or events. 3 supplies, 4 repayments, 4 withdrawals, 0 borrows. All weekday UTC; no weekend denominator. Coverage complete under collector's RPC response checks, not independently audited against every receipt; excludes liquidations, interest accrual, and other event types. Event amounts in native token units. Do not infer zero credit origination for broader periods.

## Methodological implications
Use three distinct metrics: circulating asset supply, deposited/encumbered asset amount and debt actually outstanding. Track reserve cash and utilization separately. Aave USD oracle values replace assumed USD1 token price. The observation shows USTB price USD11.308632 and USYC USD1.14650199. The existing enrichment code's flat price assumptions must not be used for these products. The new collector is independent of public dashboard and Supabase. It does not modify existing ingestion.

## Next validation stages
1. Same-block product supply and known custody/bridge inventory; exact contract and chain crosswalk, no ticker-only joins.
2. 90-day event windows with coverage flags, verified block timestamps, borrow/repay/withdrawal flows, position and e-mode state, liquidation events. Weekend UTC plus US/EU local cutoff definitions separately; report both event counts and dollar values using timestamped NAV. Do not infer emergency needs from a weekend transaction.
3. Apply comparable definitions to Kamino and Morpho isolated markets, using documented APIs/contract events. Keep market-level borrowing and per-asset collateral scope distinct. Compare pool cash, available borrowing limits, credit terms, liquidation, eligible assets; do not sum overlapping vault exposures.
4. Obtain issuer disclosures and legal eligibility for US, UK and EU nonfinancial corporate accounts. Identify publicly attested institutional cases without guessing wallet identities. Corporate adoption and off-chain collateral are not inferable from public-chain deposit data.
5. Publish only after source/date and scope audit. No claims of customer willingness to pay, actionable investment returns, or market-wide collateral utilization.
