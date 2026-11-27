def merge_sorted(a, b, key=lambda x: x):
    result = []
    i = 0
    j = 0
    len_a = len(a)
    len_b = len(b)

    while i < len_a and j < len_b:
        if key(a[i]) <= key(b[j]):
            result.append(a[i])
            i += 1
        else:
            result.append(b[j])
            j += 1

    while i < len_a:
        result.append(a[i])
        i += 1

    while j < len_b:
        result.append(b[j])
        j += 1

    return result


def second_highest_fare(fares):
    largest = None
    second = None

    for val in fares:
        if largest is None or val > largest:
            second = largest
            largest = val
        elif val != largest and (second is None or val > second):
            second = val

    return second


def duplicate_bookings(bookings):
    counts = {}
    for b in bookings:
        pair = (b["passenger_id"], b["trip_id"])
        counts[pair] = counts.get(pair, 0) + 1

    dupes = [pair for pair, cnt in counts.items() if cnt > 1]
    dupes.sort()
    return dupes


def pairs_for_budget_nested(fares, budget):
    pairs = []
    comparisons = 0
    n = len(fares)

    for i in range(n):
        for j in range(i + 1, n):
            comparisons += 1
            if fares[i] + fares[j] == budget:
                pairs.append((i, j))

    return pairs, comparisons


def pairs_for_budget_hashed(fares, budget):
    seen_indices = {}
    pairs = []
    lookups = 0

    for j, fare in enumerate(fares):
        need = budget - fare
        lookups += 1
        if need in seen_indices:
            for i in seen_indices[need]:
                pairs.append((i, j))
        seen_indices.setdefault(fare, []).append(j)

    pairs.sort()
    return pairs, lookups