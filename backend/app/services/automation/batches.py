"""2+2+1 worker batching that respects live capacity and one job per channel."""

from __future__ import annotations

from .constants import WORKER_BATCHES


def batch_for_slot(slot: int) -> dict:
    for batch in WORKER_BATCHES:
        if slot in batch["slots"]:
            return batch
    raise ValueError(f"Unknown channel slot {slot}")


def plan_assignments(
    eligible_slots: list[int],
    available_workers: int,
    active_slots: set[int],
) -> list[dict]:
    """Return channel slots to launch now, never exceeding capacity or batch size."""
    remaining = max(0, available_workers)
    planned: list[dict] = []
    claimed = set(active_slots)
    for batch in WORKER_BATCHES:
        if remaining <= 0:
            break
        batch_budget = min(batch["workers"], remaining)
        launched_in_batch = 0
        for slot in batch["slots"]:
            if launched_in_batch >= batch_budget:
                break
            if slot not in eligible_slots or slot in claimed:
                continue
            planned.append({"slot": slot, "batch_index": batch["index"], "worker_slot": launched_in_batch + 1})
            claimed.add(slot)
            launched_in_batch += 1
            remaining -= 1
        # Later batches wait until earlier eligible channels have been considered.
        earlier_waiting = [
            slot for slot in batch["slots"]
            if slot in eligible_slots and slot not in claimed
        ]
        if earlier_waiting:
            break
    return planned
