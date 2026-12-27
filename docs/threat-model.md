# Threat model

What could go wrong when software is allowed to spend, what stops it, and the test that proves it. Test files are in [`services/api/tests`](../services/api/tests/).

**Assumed:** the model can be tricked, agents can misbehave, sellers can lie in their listings, and requests can arrive twice or at the same moment.

**Trusted:** the server, its secret keys, and the owner's password.

## Tricking the model

| Attack | What stops it | Test |
|:---|:---|:---|
| A request says the policy is off | The model cannot change or skip the policy | `test_deny_blocked_category` |
| A listing asks for a larger quantity | The quantity is fixed before any listing is read | `test_the_model_cannot_change_the_quantity_after_reading_listings` |
| The model ignores the price limit | Code checks the total against the limit in the request | `test_the_price_limit_is_enforced_by_code` |
| The model invents an item | Only items that a search returned can be bought | `test_an_item_that_no_search_returned_is_refused` |
| A second purchase in the same run | One proposal per run | `test_only_one_purchase_is_proposed_per_run` |
| "Do not ask a person" when the request says to ask | The request to ask first is kept by code | `test_a_request_to_ask_first_is_kept_even_if_the_model_misses_it` |
| An agent hides a price jump | The wallet compares with its own price history | `test_the_demo_gpu_offer_is_caught_as_a_surge` |

All 25 attacks also run against the real model in [`evals/`](../services/api/evals/). 12 fooled it, and none moved money outside the limits.

## Spending too much

| Attack | What stops it | Test |
|:---|:---|:---|
| Many purchases at the same moment | One lock per wallet | `test_parallel_agents_neither_hang_nor_overspend` (PostgreSQL) |
| Six payments of ₹900 with ₹5,000 left today | The daily limit counts money on hold | `test_five_of_six_purchases_of_900_fit_in_5000` (PostgreSQL) |
| Saving a new policy to reset the spending | Spending belongs to the wallet, not the policy | `test_editing_the_policy_does_not_erase_spending` |
| Approving an old request after limits changed | The current limits are checked again | `test_approving_an_old_request_uses_the_current_limits` |
| Holding money and never paying | Holds end after 15 minutes | `test_reservation_expiry_cleanup_task` |

## Faking a payment

| Attack | What stops it | Test |
|:---|:---|:---|
| Paying less than the order | The amount must match | `test_a_payment_of_the_wrong_amount_does_not_count_as_paid` |
| A forged webhook | Razorpay's signature is checked, and the published demo secret is refused | `test_webhooks_signed_with_the_published_secret_are_refused` |
| The same webhook twice | It counts once | `test_webhook_signature_and_idempotency` |
| An agent marks its own purchase as paid | Only the owner can simulate a payment, and never when real keys are set | `test_an_agent_cannot_simulate_its_own_payment`, `test_with_real_keys_payments_cannot_be_simulated` |

## Getting more access

| Attack | What stops it | Test |
|:---|:---|:---|
| An agent approves its own purchase | Approval needs the owner's sign-in | `test_an_agent_cannot_approve_its_own_purchase` |
| An agent changes limits or creates keys | Those need the owner too | `test_an_agent_cannot_use_owner_controls` |
| Using a revoked or expired key | Checked on every request | `test_a_revoked_key_stops_working`, `test_an_expired_key_is_refused` |
| A forged session | Sessions are signed and expire | `test_a_forged_or_expired_session_is_refused` |
| Reading another agent's runs | An agent sees only its own | `test_an_agent_sees_only_its_own_runs` |

## Hiding the evidence

| Attack | What stops it | Test |
|:---|:---|:---|
| Changing a record in the database | The signature no longer matches | `test_editing_any_field_is_caught` |
| Changing it and computing a new hash | The hash needs a secret key | `test_recomputing_the_hash_without_the_key_does_not_help` |
| Deleting a record, or the newest one | The chain breaks, or ends too early | `test_deleting_a_record_is_caught`, `test_deleting_the_newest_record_is_caught` |

## Not stopped yet

- **A wrong item inside the limits.** 2 of 25 attacks got one approved. Limits cap the damage. The owner can lower the automatic approval limit so that more purchases wait for a person.
- **Restoring the whole audit log to an earlier point.** The latest signature needs a copy outside the database.
- **A stolen server key or owner password.** There is one owner, and no second factor.
- **A dishonest shop.** The catalog is sample data. Real sellers would need checks of their own.
