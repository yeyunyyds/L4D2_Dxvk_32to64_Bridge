# SPDX-License-Identifier: MIT
"""Independent exhaustive F07 small-ring scheduling model, NOT original IPC.

Single producer may publish a complete preflighted command, single consumer
may retire only the oldest already-published command. Enumerates BOTH
interleavings. This does not emulate the actual NVIDIA command/data bytes.
"""
from collections import deque
from itertools import product


def check(capacity: int, sizes: tuple[int, ...], *, naive_no_empty_wrap: bool = False) -> int:
    # State: next packet index, publisher end, consumed end, FIFO unread frames.
    initial = (0, 0, 0, ())
    seen = {initial}
    todo = deque([initial])
    found_terminal = False
    while todo:
        index, published, consumed, pending = todo.popleft()
        if index == len(sizes) and not pending:
            assert consumed == published
            found_terminal = True
            continue
        successors = []
        if pending:
            # No credit is sent before the published packet has been consumed.
            _, end, _ = pending[0]
            assert end > consumed
            successors.append((index, published, end, pending[1:]))
        if index < len(sizes):
            size = sizes[index]
            assert 1 <= size <= capacity - 1
            offset = published % capacity
            # Original ring uses >= threshold; new protocol has different wire.
            padding = capacity - offset if offset + size >= capacity else 0
            begin = published + padding
            end = begin + size
            empty_ring = published == consumed
            allowed = end - consumed <= capacity - 1 or (
                empty_ring and not naive_no_empty_wrap
            )
            if allowed:
                occupied = set()
                for earlier_begin, _, earlier_words in pending:
                    earlier = set(range(earlier_begin % capacity,
                                        earlier_begin % capacity + earlier_words))
                    assert not occupied.intersection(earlier), "earlier pending overlap"
                    occupied.update(earlier)
                current = set(range(begin % capacity, begin % capacity + size))
                assert begin % capacity + size < capacity
                assert not current.intersection(occupied), (
                    f"unread overwrite cap={capacity} sizes={sizes} "
                    f"published={published} consumed={consumed}"
                )
                successors.append((index + 1, end, consumed,
                                   pending + ((begin, end, size),)))
        if not successors:
            raise AssertionError(
                f"pre-header deadlock cap={capacity} sizes={sizes} "
                f"index={index} published={published} consumed={consumed}"
            )
        for node in successors:
            if node not in seen:
                seen.add(node)
                todo.append(node)
    assert found_terminal, f"no completion cap={capacity} sizes={sizes}"
    return len(seen)


def main() -> None:
    schedules = states = 0
    for capacity in range(3, 9):
        for n in range(1, 5):
            for sizes in product(range(1, capacity), repeat=n):
                states += check(capacity, sizes)
                schedules += 1
    try:
        # Deliberately broken model: an empty ring must not wait to clear a
        # padding gap when no earlier unpublished/unfinished payload exists.
        check(4, (1, 3), naive_no_empty_wrap=True)
    except AssertionError as err:
        assert "pre-header deadlock" in str(err)
    else:
        raise AssertionError("naive absolute credit rule escaped deadlock oracle")
    print(f"IPC1_F07_SMALL_RING_ORACLE_PASS capacities=3..8 schedules={schedules} "
          f"states={states} naive_empty_wrap_negative=1 original_ipc_untouched=1 player_ready=0")


if __name__ == "__main__":
    main()
