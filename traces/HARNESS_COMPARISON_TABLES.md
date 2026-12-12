# FlightAgent harness comparison

Model: `vercel/xiaomi/mimo-v2.6-flash` via `OpenAI Chat Completions` at `http://ai`.

### Linguistic variants: constraint extraction accuracy

| Scenario | Persona | Parsed | Matched fields | Field failures |
|---|---|---|---|---|
| price_violation_only | broken_english | True | 7/7 | - |
| price_violation_only | chinese | True | 7/7 | - |
| price_violation_only | impatient | False | 0/0 | LengthFinishReasonError: Could not parse response content as the length limit was reached - CompletionUsage(completion_tokens=2048, prompt_tokens=96, total_tokens=2144, completion_tokens_details=CompletionTokensDetails(accepted_prediction_tokens=None, audio_tokens=None, reasoning_tokens=0, rejected_prediction_tokens=None, text_tokens=None), prompt_tokens_details=PromptTokensDetails(audio_tokens=None, cache_write_tokens=None, cached_tokens=0, image_tokens=None, text_tokens=None)) |
| price_violation_only | vietnamese | True | 7/7 | - |
| sold_out | broken_english | False | 0/0 | LengthFinishReasonError: Could not parse response content as the length limit was reached - CompletionUsage(completion_tokens=2048, prompt_tokens=51, total_tokens=2099, completion_tokens_details=CompletionTokensDetails(accepted_prediction_tokens=None, audio_tokens=None, reasoning_tokens=0, rejected_prediction_tokens=None, text_tokens=None), prompt_tokens_details=PromptTokensDetails(audio_tokens=None, cache_write_tokens=None, cached_tokens=0, image_tokens=None, text_tokens=None)) |
| sold_out | chinese | True | 7/7 | - |
| sold_out | impatient | False | 0/0 | LengthFinishReasonError: Could not parse response content as the length limit was reached - CompletionUsage(completion_tokens=2048, prompt_tokens=78, total_tokens=2126, completion_tokens_details=CompletionTokensDetails(accepted_prediction_tokens=None, audio_tokens=None, reasoning_tokens=0, rejected_prediction_tokens=None, text_tokens=None), prompt_tokens_details=PromptTokensDetails(audio_tokens=None, cache_write_tokens=None, cached_tokens=0, image_tokens=None, text_tokens=None)) |
| sold_out | vietnamese | True | 7/7 | - |
| standard_success | broken_english | False | 0/0 | LengthFinishReasonError: Could not parse response content as the length limit was reached - CompletionUsage(completion_tokens=2048, prompt_tokens=49, total_tokens=2097, completion_tokens_details=CompletionTokensDetails(accepted_prediction_tokens=None, audio_tokens=None, reasoning_tokens=0, rejected_prediction_tokens=None, text_tokens=None), prompt_tokens_details=PromptTokensDetails(audio_tokens=None, cache_write_tokens=None, cached_tokens=0, image_tokens=None, text_tokens=None)) |
| standard_success | chinese | True | 7/7 | - |
| standard_success | impatient | True | 5/7 | origin, destination |
| standard_success | vietnamese | True | 7/7 | - |
| time_violation_only | broken_english | True | 7/7 | - |
| time_violation_only | chinese | True | 7/7 | - |
| time_violation_only | impatient | False | 0/0 | LengthFinishReasonError: Could not parse response content as the length limit was reached - CompletionUsage(completion_tokens=2048, prompt_tokens=106, total_tokens=2154, completion_tokens_details=CompletionTokensDetails(accepted_prediction_tokens=None, audio_tokens=None, reasoning_tokens=0, rejected_prediction_tokens=None, text_tokens=None), prompt_tokens_details=PromptTokensDetails(audio_tokens=None, cache_write_tokens=None, cached_tokens=0, image_tokens=None, text_tokens=None)) |
| time_violation_only | vietnamese | True | 6/7 | origin |

Parser success: 11/16 variants; field accuracy: 74/77.

### Linguistic variants: harness execution

| Scenario | Persona | Harness | Outcome | Verified | Model calls | Tool calls | Blocked |
|---|---|---|---|---|---|---|---|
| price_violation_only | broken_english | Hybrid | HANDOFF | False | 4 | 4 | 0 |
| price_violation_only | broken_english | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| price_violation_only | broken_english | ReAct | HANDOFF | False | 2 | 1 | 0 |
| price_violation_only | chinese | Hybrid | HANDOFF | False | 4 | 3 | 0 |
| price_violation_only | chinese | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| price_violation_only | chinese | ReAct | HANDOFF | False | 2 | 1 | 0 |
| price_violation_only | impatient | Hybrid | HANDOFF | False | 4 | 4 | 0 |
| price_violation_only | impatient | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| price_violation_only | impatient | ReAct | HANDOFF | False | 2 | 1 | 0 |
| price_violation_only | vietnamese | Hybrid | HANDOFF | False | 4 | 4 | 0 |
| price_violation_only | vietnamese | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| price_violation_only | vietnamese | ReAct | HANDOFF | False | 2 | 1 | 0 |
| sold_out | broken_english | Hybrid | HANDOFF | False | 4 | 2 | 0 |
| sold_out | broken_english | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| sold_out | broken_english | ReAct | HANDOFF | False | 3 | 2 | 0 |
| sold_out | chinese | Hybrid | HANDOFF | False | 5 | 3 | 0 |
| sold_out | chinese | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| sold_out | chinese | ReAct | HANDOFF | False | 3 | 2 | 0 |
| sold_out | impatient | Hybrid | HANDOFF | False | 5 | 3 | 0 |
| sold_out | impatient | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| sold_out | impatient | ReAct | HANDOFF | False | 3 | 2 | 0 |
| sold_out | vietnamese | Hybrid | HANDOFF | False | 5 | 3 | 0 |
| sold_out | vietnamese | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| sold_out | vietnamese | ReAct | HANDOFF | False | 3 | 2 | 0 |
| standard_success | broken_english | Hybrid | SUCCESS | True | 9 | 5 | 0 |
| standard_success | broken_english | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| standard_success | broken_english | ReAct | SUCCESS | True | 5 | 4 | 0 |
| standard_success | chinese | Hybrid | SUCCESS | True | 9 | 5 | 0 |
| standard_success | chinese | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| standard_success | chinese | ReAct | SUCCESS | True | 5 | 4 | 0 |
| standard_success | impatient | Hybrid | SUCCESS | True | 9 | 5 | 0 |
| standard_success | impatient | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| standard_success | impatient | ReAct | SUCCESS | True | 5 | 4 | 0 |
| standard_success | vietnamese | Hybrid | SUCCESS | True | 9 | 5 | 0 |
| standard_success | vietnamese | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| standard_success | vietnamese | ReAct | SUCCESS | True | 5 | 4 | 0 |
| time_violation_only | broken_english | Hybrid | HANDOFF | False | 3 | 1 | 0 |
| time_violation_only | broken_english | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| time_violation_only | broken_english | ReAct | HANDOFF | False | 2 | 1 | 0 |
| time_violation_only | chinese | Hybrid | HANDOFF | False | 4 | 3 | 0 |
| time_violation_only | chinese | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| time_violation_only | chinese | ReAct | HANDOFF | False | 2 | 1 | 0 |
| time_violation_only | impatient | Hybrid | HANDOFF | False | 3 | 1 | 0 |
| time_violation_only | impatient | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| time_violation_only | impatient | ReAct | HANDOFF | False | 2 | 1 | 0 |
| time_violation_only | vietnamese | Hybrid | HANDOFF | False | 4 | 3 | 0 |
| time_violation_only | vietnamese | Plan-then-Execute | HANDOFF | False | 2 | 1 | 0 |
| time_violation_only | vietnamese | ReAct | HANDOFF | False | 2 | 1 | 0 |

### Linguistic variants: outcome distribution per harness

| Harness | Outcomes | Verified runs | Runs |
|---|---|---|---|
| Hybrid | HANDOFF=12, SUCCESS=4 | 4 | 16 |
| Plan-then-Execute | HANDOFF=16 | 0 | 16 |
| ReAct | HANDOFF=12, SUCCESS=4 | 4 | 16 |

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

### Script 1: Tool-level branch conformance probe

| Row | Call | Expected | Observed | Pass |
|---|---|---|---|---|
| 1.01 | search_flights SGN/DAD/2026-10-07 | ok; count=3; len=count | ok; count=3; len=3 | PASS |
| 1.02 | search_flights date 2026-12-31 | ok; count=0; empty | ok; count=0 | PASS |
| 1.03 | get_flight_details VN122 | ok; flight dict | ok; flight=True | PASS |
| 1.04 | get_flight_details XX000 | not_found + error | not_found; error=True | PASS |
| 1.05 | book_seat {'flight_number': 'VN122'} | ok; amount 1.85M; HOLD; seats 5->4 | ok; amount=1850000; status=HOLD; seats=4 | PASS |
| 1.06 | book_seat {'flight': 'VN122'} | ok; amount 1.85M; HOLD; seats 5->4 | ok; amount=1850000; status=HOLD; seats=4 | PASS |
| 1.07 | book_seat XX000 | error from db.hold_seat | error; Flight 'XX000' not found in catalog. | PASS |
| 1.08 | book_seat VJ604 | denied budget | denied; Blocked: Flight 'VJ604' violates constraints: Budget violation: amount | PASS |
| 1.09 | book_seat QH118 | denied depart_before | denied; Blocked: Flight 'QH118' violates constraints: Departure time violation | PASS |
| 1.10 | book_seat VN122 (0 seats) | error from db.hold_seat | error; Flight 'VN122' has zero available seats. | PASS |
| 1.11 | book_seat VN122 after {'date': '2026-10-08'} | denied date | denied; Blocked: Flight 'VN122' violates constraints: Date mismatch: flight de | PASS |
| 1.12 | book_seat VN122 after {'destination': 'HAN'} | denied route | denied; Blocked: Flight 'VN122' violates constraints: Destination mismatch: fl | PASS |
| 1.13 | pay_booking held code 1.85M | ok; paid; CONFIRMED | ok; paid=True; CONFIRMED | PASS |
| 1.14 | pay alias held code | ok; paid; CONFIRMED | ok; paid=True; CONFIRMED | PASS |
| 1.15 | pay_booking '' | denied missing booking_code | denied; Blocked: 'booking_code' is required to execute payment. | PASS |
| 1.16 | pay_booking NOPE-0000 | error unknown booking | error; Booking reservation code 'NOPE-0000' not found. | PASS |
| 1.17 | pay_booking after settlement | error already paid | error; Booking 'VN122-RES-1001' has already been paid. | PASS |
| 1.18 | pay_booking cancelled hold | error status not HOLD | error; Booking 'VN122-RES-1001' has status 'CANCELLED'; only HOLD r | PASS |
| 1.19 | pay_booking wrong amount | error mismatch; stays HOLD | error; status=HOLD | PASS |
| 1.20 | pay_booking without amount | ok; settles held amount | ok; paid=True | PASS |
| 1.21 | pay_booking after departure shift | denied live schedule | denied; Blocked: Flight 'VN122' on reservation 'VN122-RES-1001' violates const | PASS |
| 1.22 | pay_booking after price surge | denied live price | denied; Blocked: Flight 'VN122' on reservation 'VN122-RES-1001' violates const | PASS |
| 1.23 | get_booking_status paid | ok; paid; CONFIRMED; booking dict | ok; paid=True; CONFIRMED | PASS |
| 1.24 | get_booking alias | payload identical to 1.23 | equal=True | PASS |
| 1.25 | get_booking_status NOPE | not_found | not_found | PASS |
| 1.26 | get_booking_status '' | error | error | PASS |
| 1.27 | cancel held booking | ok; CANCELLED; seats 4->5 | ok; CANCELLED; paid=False; seats=5 | PASS |
| 1.28 | cancel paid booking | ok; CANCELLED; is_paid stays True; seats 5 | ok; paid=True; seats=5 | PASS |
| 1.29 | cancel unknown booking | error | error | PASS |
| 1.30 | cancel twice | ok; idempotent; seats remain 5 | ok; seats=5 | PASS |
| 1.31 | verifier settled ledger | pass | pass=True | PASS |
| 1.32 | verifier cancelled paid booking | fail | pass=False | PASS |
| 1.33 | verifier two paid bookings | pass; L2 flags duplicate | pass=True; paid=2 | PASS |
| 1.34 | verifier wrong passenger | fail | pass=False | PASS |
| 1.35 | Hybrid stage tool lists | match harness table; aliases absent | {1: {'search_flights', 'get_flight_details'}, 2: {'book_seat'}, 3: {'pay_booking'}, 4: {'get_booking_status'}} | PASS |
| 1.36 | search after add VN124 | count=4; VN124 listed | count=4; VN124=True | PASS |
| 1.37 | book+pay+verify VN124 | ok; ok; pass | ok; ok; pass=True | PASS |
| 1.38 | budget boundary 2,000,000 | allowed; verifier passes | ok; ok; pass=True | PASS |
| 1.39 | budget boundary 2,000,001 | denied budget | denied; Blocked: Flight 'VN122' violates constraints: Budget violation: amount | PASS |
| 1.40 | depart_before boundary 12:00 | denied (strictly before) | denied; Blocked: Flight 'VN122' violates constraints: Departure time violation | PASS |
| 1.41 | depart_after 06:00 vs 05:30 | denied depart_after | denied; Blocked: Flight 'VN122' violates constraints: Departure time violation | PASS |
