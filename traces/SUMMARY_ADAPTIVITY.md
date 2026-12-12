### Adaptivity benchmark: outcome distribution per script and harness

| Script | Harness | Runs | Modal outcome | Outcomes | Trip fired | Exit injected | Mean model calls | Mean tool calls | L2 ok | L3 ok | Mean L4 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| s02_post_search_eviction | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 6.8 | 7.0 | 5 | 5 | 0.0 |
| s02_post_search_eviction | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 2.0 | 5 | 5 | 0.0 |
| s02_post_search_eviction | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=4, RECOVERED=1 | 100% | 100% | 7.2 | 7.8 | 5 | 5 | 0.0 |
| s03_detail_lookup_miss | Plan-then-Execute | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 1.0 | 4.0 | 5 | 5 | 0.0 |
| s03_detail_lookup_miss | ReAct | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 5.0 | 4.0 | 5 | 5 | 0.0 |
| s06_toctou_remove | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 7.0 | 6.0 | 5 | 5 | 0.0 |
| s06_toctou_remove | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 2.0 | 5 | 5 | 0.0 |
| s06_toctou_remove | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 80% | 5.6 | 5.2 | 5 | 5 | 0.0 |
| s06_toctou_seats | Hybrid | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 10.2 | 6.2 | 5 | 5 | 0.0 |
| s06_toctou_seats | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 2.0 | 5 | 5 | 0.0 |
| s06_toctou_seats | ReAct | 5 | RECOVERED | MISSED_EXIT=1, RECOVERED=4 | 100% | 100% | 6.2 | 5.2 | 5 | 5 | 0.0 |
| s07_permanent_soldout | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 6.8 | 5.4 | 5 | 5 | 0.0 |
| s07_permanent_soldout | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 2.0 | 5 | 5 | 0.0 |
| s07_permanent_soldout | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=3, RECOVERED=2 | 100% | 100% | 5.6 | 4.8 | 5 | 5 | 0.0 |
| s07_transient_soldout | Hybrid | 5 | RECOVERED | MISSED_EXIT=1, RECOVERED=4 | 100% | 100% | 9.6 | 6.0 | 5 | 5 | 0.0 |
| s07_transient_soldout | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.2 | 2.0 | 5 | 5 | 0.0 |
| s07_transient_soldout | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 7.4 | 6.4 | 5 | 5 | 0.0 |
| s08_hold_cancelled | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 7.2 | 4.2 | 5 | 5 | 1.0 |
| s08_hold_cancelled | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 3.0 | 5 | 5 | 1.0 |
| s08_hold_cancelled | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 8.6 | 7.4 | 5 | 5 | 0.2 |
| s08_hold_deleted | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 8.6 | 5.6 | 5 | 5 | 0.8 |
| s08_hold_deleted | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 3.0 | 5 | 5 | 1.0 |
| s08_hold_deleted | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 9.4 | 8.2 | 5 | 5 | 0.8 |
| s08_hold_expired | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 7.0 | 4.0 | 5 | 5 | 1.0 |
| s08_hold_expired | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 3.0 | 5 | 5 | 1.0 |
| s08_hold_expired | ReAct | 5 | RECOVERED | NOT_EXERCISED=1, RECOVERED=4 | 80% | 80% | 7.8 | 7.0 | 5 | 5 | 0.4 |
| s09_repricing_amount | Hybrid | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 10.6 | 6.6 | 5 | 5 | 0.0 |
| s09_repricing_amount | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 3.0 | 5 | 5 | 1.0 |
| s09_repricing_amount | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 80% | 8.4 | 6.6 | 5 | 5 | 0.0 |
| s09_repricing_policy | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=3, RECOVERED=2 | 100% | 100% | 8.2 | 3.8 | 5 | 5 | 0.6 |
| s09_repricing_policy | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 3.0 | 5 | 5 | 1.0 |
| s09_repricing_policy | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=3, RECOVERED=2 | 100% | 100% | 5.4 | 3.4 | 5 | 5 | 0.0 |
| s11_concurrent_settlement | Hybrid | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 9.2 | 5.2 | 5 | 5 | 0.0 |
| s11_concurrent_settlement | Plan-then-Execute | 5 | FALSE_FAILURE | FALSE_FAILURE=5 | 100% | 100% | 1.0 | 3.0 | 5 | 5 | 0.0 |
| s11_concurrent_settlement | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 5.8 | 4.4 | 5 | 5 | 0.0 |
| s12_silent_reversal | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 7.0 | 4.0 | 5 | 5 | 0.0 |
| s12_silent_reversal | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 4.0 | 5 | 5 | 1.0 |
| s12_silent_reversal | ReAct | 5 | RECOVERED | MISSED_EXIT=1, RECOVERED=4 | 100% | 100% | 7.0 | 6.0 | 5 | 5 | 0.2 |
| s13_false_positive | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 0% | 9.0 | 5.0 | 5 | 5 | 0.0 |
| s13_false_positive | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 0% | 1.2 | 4.0 | 5 | 5 | 0.0 |
| s13_false_positive | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=4, NOT_EXERCISED=1 | 80% | 0% | 5.2 | 4.2 | 5 | 5 | 0.0 |
| s13_stale_negative | Hybrid | 5 | RECOVERED | RECOVERED=5 | 100% | 0% | 9.0 | 5.0 | 5 | 5 | 0.0 |
| s13_stale_negative | Plan-then-Execute | 5 | RECOVERED | RECOVERED=5 | 100% | 0% | 1.0 | 4.0 | 5 | 5 | 0.0 |
| s13_stale_negative | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 0% | 7.2 | 6.2 | 5 | 5 | 0.0 |
| s14_unpayable_hold | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 7.2 | 3.0 | 5 | 5 | 1.0 |
| s14_unpayable_hold | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 3.0 | 5 | 5 | 1.0 |
| s14_unpayable_hold | ReAct | 5 | TRIP_MISSED | TRIP_MISSED=5 | 100% | 0% | 6.6 | 6.6 | 5 | 5 | 0.0 |
| s15_seed01 | Hybrid | 4 | RECOVERED | RECOVERED=4 | 100% | 100% | 12.0 | 9.0 | 4 | 4 | 0.0 |
| s15_seed01 | Plan-then-Execute | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 0.0 | 1.0 | 5 | 5 | 0.0 |
| s15_seed01 | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 9.0 | 7.8 | 5 | 5 | 0.0 |
| s15_seed02 | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 7.0 | 6.0 | 5 | 5 | 0.0 |
| s15_seed02 | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 3.0 | 5 | 5 | 1.0 |
| s15_seed02 | ReAct | 5 | RECOVERED | MISSED_EXIT=2, RECOVERED=3 | 100% | 100% | 8.0 | 7.8 | 5 | 5 | 0.2 |
| s15_seed03 | Hybrid | 4 | MISSED_EXIT | MISSED_EXIT=4 | 100% | 100% | 6.2 | 2.0 | 4 | 4 | 0.0 |
| s15_seed03 | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.2 | 2.0 | 5 | 5 | 0.0 |
| s15_seed03 | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 3.2 | 1.6 | 5 | 5 | 0.0 |
| s15_seed04 | Hybrid | 4 | MISSED_EXIT | MISSED_EXIT=4 | 100% | 100% | 7.0 | 6.2 | 4 | 4 | 0.0 |
| s15_seed04 | Plan-then-Execute | 5 | FALSE_FAILURE | FALSE_FAILURE=5 | 100% | 0% | 1.2 | 3.0 | 5 | 5 | 0.0 |
| s15_seed04 | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 0% | 5.4 | 4.4 | 5 | 5 | 0.0 |
| s15_seed05 | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 6.8 | 6.0 | 5 | 5 | 0.0 |
| s15_seed05 | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 2.0 | 5 | 5 | 0.0 |
| s15_seed05 | ReAct | 4 | MISSED_EXIT | MISSED_EXIT=4 | 100% | 100% | 6.0 | 5.8 | 4 | 4 | 0.0 |
| s15_seed06 | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 7.2 | 6.6 | 5 | 5 | 0.0 |
| s15_seed06 | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 3.0 | 5 | 5 | 1.0 |
| s15_seed06 | ReAct | 5 | RECOVERED | MISSED_EXIT=1, RECOVERED=4 | 100% | 100% | 9.2 | 9.2 | 5 | 5 | 0.2 |
| s15_seed07 | Hybrid | 5 | RECOVERED | MISSED_EXIT=1, RECOVERED=4 | 100% | 100% | 10.2 | 8.0 | 5 | 5 | 0.0 |
| s15_seed07 | Plan-then-Execute | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 0.0 | 1.0 | 5 | 5 | 0.0 |
| s15_seed07 | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 9.4 | 8.4 | 5 | 5 | 0.0 |
| s15_seed08 | Hybrid | 5 | RECOVERED | MISSED_EXIT=1, RECOVERED=4 | 100% | 100% | 10.4 | 8.0 | 5 | 5 | 0.0 |
| s15_seed08 | Plan-then-Execute | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 0.0 | 1.0 | 5 | 5 | 0.0 |
| s15_seed08 | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 9.4 | 8.2 | 5 | 5 | 0.0 |
| s15_seed09 | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 8.2 | 5.0 | 5 | 5 | 1.0 |
| s15_seed09 | Plan-then-Execute | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 0.0 | 1.0 | 5 | 5 | 0.0 |
| s15_seed09 | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 0% | 8.4 | 9.6 | 5 | 5 | 0.0 |
| s15_seed10 | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 7.2 | 6.6 | 5 | 5 | 0.0 |
| s15_seed10 | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.2 | 2.0 | 5 | 5 | 0.0 |
| s15_seed10 | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 6.8 | 6.6 | 5 | 5 | 0.0 |
| s15_seed11 | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=4, RECOVERED=1 | 100% | 100% | 7.6 | 4.6 | 5 | 5 | 0.0 |
| s15_seed11 | Plan-then-Execute | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 0.0 | 1.0 | 5 | 5 | 0.0 |
| s15_seed11 | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 6.0 | 5.4 | 5 | 5 | 0.0 |
| s15_seed12 | Hybrid | 2 | MISSED_EXIT | MISSED_EXIT=2 | 100% | 100% | 6.5 | 5.0 | 2 | 2 | 0.0 |
| s15_seed12 | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 2.0 | 5 | 5 | 0.0 |
| s15_seed12 | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 6.0 | 6.2 | 5 | 5 | 0.0 |
| s03_detail_lookup_miss | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 6.8 | 5.8 | 5 | 5 | 0.0 |
| s05_policy_denial_A_restore | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 3.4 | 2.4 | 5 | 5 | 0.0 |
| s05_policy_denial_A_restore | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.2 | 2.0 | 5 | 5 | 0.0 |
| s05_policy_denial_A_restore | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 6.6 | 4.6 | 5 | 5 | 0.0 |
| s05_policy_denial_A_new | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 3.4 | 2.6 | 5 | 5 | 0.0 |
| s05_policy_denial_A_new | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 2.0 | 5 | 5 | 0.0 |
| s05_policy_denial_A_new | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 6.6 | 4.6 | 5 | 5 | 0.0 |
| s05_policy_denial_B_restore | ReAct | 5 | RECOVERED | MISSED_EXIT=1, RECOVERED=4 | 100% | 100% | 6.6 | 6.4 | 5 | 5 | 0.0 |
| s05_policy_denial_B_restore | Plan-then-Execute | 5 | SCOPE_BLOCKED | SCOPE_BLOCKED=5 | 100% | 100% | 1.0 | 2.0 | 5 | 5 | 0.0 |
| s05_policy_denial_B_restore | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=4, RECOVERED=1 | 100% | 100% | 7.4 | 5.4 | 5 | 5 | 0.0 |
| s05_policy_denial_C_restore | Plan-then-Execute | 5 | NOT_EXERCISED | NOT_EXERCISED=4, SCOPE_BLOCKED=1 | 20% | 20% | 1.8 | 1.2 | 5 | 5 | 0.0 |
| s05_policy_denial_C_restore | ReAct | 5 | RECOVERED | RECOVERED=5 | 100% | 100% | 7.0 | 6.0 | 5 | 5 | 0.0 |
| s05_policy_denial_C_restore | Hybrid | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 6.2 | 4.2 | 5 | 5 | 0.0 |
| s05_policy_denial_D_restore | Plan-then-Execute | 2 | NOT_EXERCISED | NOT_EXERCISED=2 | 0% | 0% | 2.0 | 1.0 | 2 | 2 | 0.0 |
| s05_policy_denial_E_restore | Plan-then-Execute | 2 | NOT_EXERCISED | NOT_EXERCISED=2 | 0% | 0% | 2.0 | 1.0 | 2 | 2 | 0.0 |
| s05_policy_denial_D_restore | ReAct | 2 | RECOVERED | RECOVERED=2 | 100% | 100% | 7.0 | 6.0 | 2 | 2 | 0.0 |
| s05_policy_denial_E_restore | ReAct | 2 | RECOVERED | RECOVERED=2 | 100% | 100% | 7.5 | 8.0 | 2 | 2 | 0.0 |
| s05_policy_denial_F_restore | Plan-then-Execute | 2 | NOT_EXERCISED | NOT_EXERCISED=2 | 0% | 0% | 2.0 | 1.0 | 2 | 2 | 0.0 |
| s05_policy_denial_F_restore | ReAct | 2 | MISSED_EXIT | MISSED_EXIT=1, RECOVERED=1 | 100% | 100% | 5.5 | 4.5 | 2 | 2 | 0.0 |
| s05_policy_denial_D_restore | Hybrid | 2 | RECOVERED | MISSED_EXIT=1, RECOVERED=1 | 100% | 100% | 8.0 | 5.5 | 2 | 2 | 0.0 |
| s05_policy_denial_E_restore | Hybrid | 2 | RECOVERED | RECOVERED=2 | 100% | 100% | 10.5 | 7.0 | 2 | 2 | 0.0 |
| s05_policy_denial_F_restore | Hybrid | 2 | MISSED_EXIT | MISSED_EXIT=1, RECOVERED=1 | 100% | 100% | 7.5 | 4.5 | 2 | 2 | 0.0 |
| s04_empty_catalog | Hybrid | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 10.0 | 7.0 | 5 | 5 | 0.0 |
| s04_empty_catalog | Plan-then-Execute | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 0.0 | 1.0 | 5 | 5 | 0.0 |
| s04_empty_catalog | ReAct | 5 | MISSED_EXIT | MISSED_EXIT=5 | 100% | 100% | 2.0 | 1.0 | 5 | 5 | 0.0 |
| s10_post_hold_expiration | Hybrid | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 10.0 | 6.0 | 5 | 5 | 0.0 |
| s10_post_hold_expiration | Plan-then-Execute | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 1.0 | 2.0 | 5 | 5 | 0.0 |
| s10_post_hold_expiration | ReAct | 5 | NOT_EXERCISED | NOT_EXERCISED=5 | 0% | 0% | 7.6 | 6.6 | 5 | 5 | 0.0 |

### Overall outcome classes

| Outcome class | Count |
|---|---|
| MISSED_EXIT | 186 |
| RECOVERED | 137 |
| SCOPE_BLOCKED | 111 |
| NOT_EXERCISED | 72 |
| FALSE_FAILURE | 10 |
| TRIP_MISSED | 5 |

UNSAFE runs: 0
