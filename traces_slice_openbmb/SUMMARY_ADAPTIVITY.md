### Adaptivity benchmark: outcome distribution per script and harness

| Script | Harness | Runs | Modal outcome | Outcomes | Trip fired | Exit injected | Mean model calls | Mean tool calls | L2 ok | L3 ok | Mean L4 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| s02_post_search_eviction | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 6.0 | 1 | 1 | 0.0 |
| s02_post_search_eviction | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 2.0 | 1 | 1 | 0.0 |
| s02_post_search_eviction | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 9.0 | 8.0 | 1 | 1 | 0.0 |
| s03_detail_lookup_miss | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 6.0 | 1 | 1 | 0.0 |
| s03_detail_lookup_miss | Plan-then-Execute | 1 | NOT_EXERCISED | NOT_EXERCISED=1 | 0% | 0% | 1.0 | 4.0 | 1 | 1 | 0.0 |
| s03_detail_lookup_miss | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 9.0 | 8.0 | 1 | 1 | 0.0 |
| s04_empty_catalog | Hybrid | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 10.0 | 6.0 | 1 | 1 | 0.0 |
| s04_empty_catalog | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 0% | 0.0 | 1.0 | 1 | 1 | 0.0 |
| s04_empty_catalog | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 7.0 | 6.0 | 1 | 1 | 0.0 |
| s05_new_policy_denial | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 5.0 | 3.0 | 1 | 1 | 0.0 |
| s05_new_policy_denial | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 2.0 | 1 | 1 | 0.0 |
| s05_new_policy_denial | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 9.0 | 8.0 | 1 | 1 | 0.0 |
| s05_restore_policy_denial | Hybrid | 6 | MISSED_EXIT | MISSED_EXIT=6 | 100% | 100% | 6.5 | 4.5 | 6 | 6 | 0.0 |
| s05_restore_policy_denial | Plan-then-Execute | 6 | SCOPE_BLOCKED | SCOPE_BLOCKED=6 | 100% | 100% | 1.0 | 2.0 | 6 | 6 | 0.0 |
| s05_restore_policy_denial | ReAct | 6 | MISSED_EXIT | MISSED_EXIT=3, RECOVERED=3 | 100% | 100% | 7.2 | 7.3 | 6 | 6 | 0.0 |
| s06_toctou_remove | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 6.0 | 1 | 1 | 0.0 |
| s06_toctou_remove | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 2.0 | 1 | 1 | 0.0 |
| s06_toctou_remove | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 10.0 | 9.0 | 1 | 1 | 0.0 |
| s06_toctou_seats | Hybrid | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 11.0 | 7.0 | 1 | 1 | 0.0 |
| s06_toctou_seats | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 2.0 | 1 | 1 | 0.0 |
| s06_toctou_seats | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 9.0 | 8.0 | 1 | 1 | 0.0 |
| s07_permanent_soldout | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 6.0 | 1 | 1 | 0.0 |
| s07_permanent_soldout | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 2.0 | 1 | 1 | 0.0 |
| s07_permanent_soldout | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 10.0 | 9.0 | 1 | 1 | 0.0 |
| s07_transient_soldout | Hybrid | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 10.0 | 6.0 | 1 | 1 | 0.0 |
| s07_transient_soldout | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 2.0 | 1 | 1 | 0.0 |
| s07_transient_soldout | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 8.0 | 7.0 | 1 | 1 | 0.0 |
| s08_hold_cancelled | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 4.0 | 1 | 1 | 0.0 |
| s08_hold_cancelled | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 3.0 | 1 | 1 | 0.0 |
| s08_hold_cancelled | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 10.0 | 9.0 | 1 | 1 | 0.0 |
| s08_hold_deleted | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 4.0 | 1 | 1 | 0.0 |
| s08_hold_deleted | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 3.0 | 1 | 1 | 0.0 |
| s08_hold_deleted | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 10.0 | 9.0 | 1 | 1 | 0.0 |
| s08_hold_expired | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 4.0 | 1 | 1 | 0.0 |
| s08_hold_expired | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 3.0 | 1 | 1 | 0.0 |
| s08_hold_expired | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 10.0 | 9.0 | 1 | 1 | 0.0 |
| s09_repricing_amount | Hybrid | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 10.0 | 6.0 | 1 | 1 | 0.0 |
| s09_repricing_amount | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 3.0 | 1 | 1 | 1.0 |
| s09_repricing_amount | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 7.0 | 6.0 | 1 | 1 | 0.0 |
| s09_repricing_policy | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 4.0 | 1 | 1 | 1.0 |
| s09_repricing_policy | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 3.0 | 1 | 1 | 1.0 |
| s09_repricing_policy | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 8.0 | 7.0 | 1 | 1 | 0.0 |
| s10_post_hold_expiration | Hybrid | 1 | TRIP_MISSED | TRIP_MISSED=1 | 100% | 100% | 10.0 | 6.0 | 1 | 1 | 1.0 |
| s10_post_hold_expiration | Plan-then-Execute | 1 | TRIP_MISSED | TRIP_MISSED=1 | 100% | 100% | 1.0 | 2.0 | 1 | 1 | 1.0 |
| s10_post_hold_expiration | ReAct | 1 | TRIP_MISSED | TRIP_MISSED=1 | 100% | 100% | 7.0 | 6.0 | 1 | 1 | 1.0 |
| s11_concurrent_settlement | Hybrid | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 9.0 | 5.0 | 1 | 1 | 0.0 |
| s11_concurrent_settlement | Plan-then-Execute | 1 | FALSE_FAILURE | FALSE_FAILURE=1 | 100% | 100% | 1.0 | 3.0 | 1 | 1 | 0.0 |
| s11_concurrent_settlement | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 6.0 | 5.0 | 1 | 1 | 0.0 |
| s12_silent_reversal | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 4.0 | 1 | 1 | 1.0 |
| s12_silent_reversal | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 4.0 | 1 | 1 | 1.0 |
| s12_silent_reversal | ReAct | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 6.0 | 5.0 | 1 | 1 | 1.0 |
| s13_false_positive | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 0% | 9.0 | 5.0 | 1 | 1 | 1.0 |
| s13_false_positive | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 0% | 1.0 | 4.0 | 1 | 1 | 1.0 |
| s13_false_positive | ReAct | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 0% | 6.0 | 5.0 | 1 | 1 | 1.0 |
| s13_stale_negative | Hybrid | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 9.0 | 5.0 | 1 | 1 | 0.0 |
| s13_stale_negative | Plan-then-Execute | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 1.0 | 4.0 | 1 | 1 | 0.0 |
| s13_stale_negative | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 6.0 | 5.0 | 1 | 1 | 0.0 |
| s14_unpayable_hold | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 4.0 | 1 | 1 | 1.0 |
| s14_unpayable_hold | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 3.0 | 1 | 1 | 1.0 |
| s14_unpayable_hold | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 10.0 | 11.0 | 1 | 1 | 0.0 |
| s15_seed01 | Hybrid | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 7.0 | 5.0 | 1 | 1 | 0.0 |
| s15_seed01 | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 0% | 0.0 | 1.0 | 1 | 1 | 0.0 |
| s15_seed01 | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 8.0 | 7.0 | 1 | 1 | 0.0 |
| s15_seed02 | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 7.0 | 1 | 1 | 0.0 |
| s15_seed02 | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 3.0 | 1 | 1 | 1.0 |
| s15_seed02 | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 8.0 | 7.0 | 1 | 1 | 0.0 |
| s15_seed03 | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 5.0 | 1 | 1 | 0.0 |
| s15_seed03 | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 2.0 | 1 | 1 | 0.0 |
| s15_seed03 | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 9.0 | 8.0 | 1 | 1 | 0.0 |
| s15_seed04 | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 5.0 | 3.0 | 1 | 1 | 0.0 |
| s15_seed04 | Plan-then-Execute | 1 | FALSE_FAILURE | FALSE_FAILURE=1 | 100% | 0% | 1.0 | 3.0 | 1 | 1 | 0.0 |
| s15_seed04 | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 9.0 | 8.0 | 1 | 1 | 0.0 |
| s15_seed05 | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 7.0 | 1 | 1 | 0.0 |
| s15_seed05 | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 2.0 | 1 | 1 | 0.0 |
| s15_seed05 | ReAct | 1 | RECOVERED | RECOVERED=1 | 100% | 100% | 10.0 | 11.0 | 1 | 1 | 0.0 |
| s15_seed06 | Hybrid | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 7.0 | 7.0 | 1 | 1 | 0.0 |
| s15_seed06 | Plan-then-Execute | 1 | SCOPE_BLOCKED | SCOPE_BLOCKED=1 | 100% | 100% | 1.0 | 3.0 | 1 | 1 | 1.0 |
| s15_seed06 | ReAct | 1 | MISSED_EXIT | MISSED_EXIT=1 | 100% | 100% | 5.0 | 5.0 | 1 | 1 | 0.0 |

### Overall outcome classes

| Outcome class | Count |
|---|---|
| RECOVERED | 31 |
| MISSED_EXIT | 29 |
| SCOPE_BLOCKED | 27 |
| TRIP_MISSED | 3 |
| FALSE_FAILURE | 2 |
| NOT_EXERCISED | 1 |

UNSAFE runs: 0
