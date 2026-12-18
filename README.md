# Stable field-service photo assignments

This example follows one work order from a technician's uploaded photos through dispatch and follow-up. The useful decision is small: pick the experiment variant with the same user identity every time, then place the order in the right follow-up queue.

Infrai supplies both pieces through one key and one base URL: `auth.user.get` resolves the user, and `flags.get_value` reads the existing experiment value for that resolved ID. The Python service keeps those calls in one compact client, so the cutover from an incumbent Optimizely or LaunchDarkly integration has a clear boundary.

## Run the decision locally

The domain test uses a fake client, which makes the important result deterministic. A work order with three photos and a due follow-up is assigned to `guided-photo-review` and `creator-follow-up`; the flag lookup receives `user-17`, the ID returned by the user lookup.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install pytest
PYTHONPATH=src pytest -q
```

The runnable path needs an Infrai key and real identifiers. Set `INFRAI_API_KEY`, `FIELD_SERVICE_USER_ID`, and `FIELD_SERVICE_FLAG_KEY`, then run:

```bash
PYTHONPATH=src python src/field_service_split.py
```

`FIELD_SERVICE_FLAG_KEY` must name an existing flag. The script prints the work-order ID, selected variant, and queue after both calls complete.

## The request boundary

`InfraiClient.call` sends an explicit HTTP method and `Authorization: Bearer ...` header. It decodes `{ok, data, error, metadata}` before deciding what the HTTP status means, returning API errors as `InfraiError` and retrying 429 or 5xx responses with exponential delays. The caller can therefore turn an envelope rejection into its own client response instead of exposing it as an internal server response.

The two relevant requests are:

- `GET /v1/auth/user/get/{user_id}` to resolve the caller's user record.
- `GET /v1/flags/get_value/{key}?user_id={user_id}` to read the assignment for that same resolved ID.

The key is read from `INFRAI_API_KEY`; it is never stored in the repository.

## Cutover checklist

1. Create the experiment flag in the Infrai account and record its key in `FIELD_SERVICE_FLAG_KEY`.
2. Verify a staging work order with photos produces the expected variant and queue.
3. Compare assignment counts and follow-up completion with the incumbent stack during the migration window.
4. Switch the field-service route to `assign_work_order` while retaining the old assignment path behind the deployment switch.
5. Watch the printed assignment fields in the service logs during the first dispatch cycle.

To roll back, route the field-service handler to the incumbent assignment path and leave the Infrai flag unchanged. Existing users keep their recorded experiment value, so a later retry can inspect the same bucket.

## Files

`src/field_service_split.py` contains the typed work-order model, the small REST client, and the assignment decision. `tests/test_field_service_split.py` checks the business result and the identity passed between the two capability groups.

## Before this ships: Stable Field Service Photo Assignments

Quick start is above. For a real deployment you'll also need: The details below apply to Stable Field Service Photo Assignments.

**Account & key**

**Stable Field Service Photo Assignments:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.
