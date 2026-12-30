def diagnose(rows: list[dict[str, int | None]]) -> str:
    if len(rows) != 8:
        return "unknown"

    def interval_intersection(
        intervals: list[tuple[int, int]],
    ) -> tuple[int, int] | None:
        if not intervals:
            return None
        lo = max(a for a, _ in intervals)
        hi = min(b for _, b in intervals)
        return (lo, hi) if lo <= hi else None

    def max_interval_distance(a: tuple[int, int], b: tuple[int, int]) -> int:
        lo_a, hi_a = a
        lo_b, hi_b = b
        return max(abs(hi_a - lo_b), abs(hi_b - lo_a))

    target_intervals: list[tuple[int, int]] = []
    for row in rows:
        ty = row.get("track_y")
        if ty is not None:
            target_intervals.append((ty - 1_500_000, ty + 1_500_000))

    target_inter = interval_intersection(target_intervals)
    if target_inter is None:
        return "unknown"

    votes_above: list[bool] = []
    votes_below: list[bool] = []

    for i in range(3, 8):
        ref_row = rows[i]
        ref_speed = ref_row.get("reference")
        px = ref_row.get("packet_x")
        py = ref_row.get("packet_y")
        if ref_speed is None or px is None or py is None:
            continue

        possible_j: list[int] = []
        positive_matches = 0

        for j in range(i - 3, i + 1):
            cand_row = rows[j]
            tx = cand_row.get("track_x")
            ty = cand_row.get("track_y")
            if tx is None or ty is None:
                possible_j.append(j)
                continue

            if abs(px - tx) > 3_000_000 or abs(py - ty) > 3_000_000:
                continue

            possible_j.append(j)
            positive_matches += 1

        if not possible_j or positive_matches < 1:
            continue

        directions: set[int] = set()
        speeds_valid = True

        for j in possible_j:
            cand_row = rows[j]
            local = cand_row.get("local")
            radio = cand_row.get("radio")
            if local is None or radio is None:
                speeds_valid = False
                break

            above_local = (local - ref_speed) > 320_000
            above_radio = (radio - ref_speed) > 320_000
            below_local = (ref_speed - local) > 320_000
            below_radio = (ref_speed - radio) > 320_000

            if above_local and above_radio:
                directions.add(1)
            elif below_local and below_radio:
                directions.add(-1)
            else:
                speeds_valid = False
                break

        if not speeds_valid or len(directions) != 1:
            continue

        direction = next(iter(directions))
        packet_interval = (py - 1_500_000, py + 1_500_000)
        certified = max_interval_distance(target_inter, packet_interval) < 3_600_000

        if direction == 1:
            votes_above.append(certified)
        else:
            votes_below.append(certified)

    if len(votes_above) >= 3 and any(votes_above):
        return "shared"
    if len(votes_below) >= 3 and any(votes_below):
        return "shared"
    return "unknown"
