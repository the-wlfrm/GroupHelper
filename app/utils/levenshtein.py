def levenshtein_distance(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]


def find_student(query: str, students: list[dict]) -> str | None:
    query = query.lower()
    best_match = None
    min_dist = float("inf")

    for student in students:
        full_name = student["full_name"]
        surname = full_name.split()[0]

        dist_full = levenshtein_distance(query, full_name)
        dist_surname = levenshtein_distance(query, surname)

        current_dist = min(dist_full, dist_surname)

        if current_dist < min_dist:
            min_dist = current_dist
            best_match = full_name

    if min_dist <= 3:
        return best_match
    return None