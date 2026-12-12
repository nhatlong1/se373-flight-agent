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
