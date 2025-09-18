import random
import pandas as pd

def generate_timetable(num_courses, courses, slots_per_day, num_rooms, num_days,
                       num_iterations, evaporation_rate, num_ants, teacher_map):
    default_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    days = default_days[:num_days] if num_days <= len(default_days) else [f"Day {i+1}" for i in range(num_days)]

    pheromone = {c: 1.0 for c in courses}
    best_timetable = None
    best_score = float("inf")

    def evaluate_timetable(timetable):
        score = 0
        df = pd.DataFrame(timetable, columns=["Day", "Time Slot", "Room", "Course"])

        for (day, slot), group in df.groupby(["Day", "Time Slot"]):
            if group["Course"].duplicated().any():
                score += 1

        day_course_count = {}
        for (day, slot, room, course) in timetable:
            key = (day, course)
            day_course_count[key] = day_course_count.get(key, 0) + 1
            if day_course_count[key] > 1:
                score += 5

        teacher_slot = {}
        for (day, slot, room, course) in timetable:
            teacher = teacher_map.get(course)
            if not teacher:
                continue
            key = (day, slot, teacher)
            if key in teacher_slot:
                score += 10
            else:
                teacher_slot[key] = True

        return score

    for iteration in range(num_iterations):
        all_timetables = []
        scores = []

        for ant in range(num_ants):
            timetable = []

            total_slots = num_days * slots_per_day * num_rooms
            base_quota = total_slots // len(courses)
            remainder = total_slots % len(courses)

            course_quota = {c: base_quota for c in courses}
            for i in range(remainder):
                course_quota[courses[i]] += 1

            for day in days:
                used_today = set()
                for slot in range(1, slots_per_day + 1):
                    for room in range(1, num_rooms + 1):
                        available_courses = [c for c in courses if course_quota[c] > 0 and c not in used_today]

                        if not available_courses:
                            available_courses = [c for c in courses if course_quota[c] > 0]
                            if not available_courses:
                                available_courses = courses

                        total_ph = sum(pheromone[c] for c in available_courses)
                        probs = [pheromone[c] / total_ph for c in available_courses]
                        chosen_course = random.choices(available_courses, probs)[0]

                        course_quota[chosen_course] -= 1
                        used_today.add(chosen_course)
                        timetable.append([day, slot, room, chosen_course])

            score = evaluate_timetable(timetable)
            df = pd.DataFrame(timetable, columns=["Day", "Time Slot", "Room", "Course"])
            all_timetables.append(df)
            scores.append(score)

        min_idx = scores.index(min(scores))
        if scores[min_idx] < best_score:
            best_score = scores[min_idx]
            best_timetable = all_timetables[min_idx]

        for c in pheromone:
            pheromone[c] *= (1 - evaporation_rate)
        for course in best_timetable["Course"]:
            pheromone[course] += 1.0 / (1 + best_score)

    teacher_matrix = {}
    for day in days:
        day_df = best_timetable[best_timetable["Day"] == day].copy()
        day_df["Teacher"] = day_df["Course"].map(lambda c: teacher_map.get(c, "TBD"))
        pivot_course = day_df.pivot(index="Time Slot", columns="Room", values="Course")
        pivot_teacher = day_df.pivot(index="Time Slot", columns="Room", values="Teacher")
        teacher_matrix[day] = (pivot_course, pivot_teacher)

    return best_timetable, best_score, teacher_matrix
import random
import pandas as pd

def generate_timetable(num_courses, courses, slots_per_day, num_rooms, num_days,
                       num_iterations, evaporation_rate, num_ants, teacher_map):
    default_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    days = default_days[:num_days] if num_days <= len(default_days) else [f"Day {i+1}" for i in range(num_days)]

    pheromone = {c: 1.0 for c in courses}
    best_timetable = None
    best_score = float("inf")

    def evaluate_timetable(timetable):
        score = 0
        df = pd.DataFrame(timetable, columns=["Day", "Time Slot", "Room", "Course"])

        for (day, slot), group in df.groupby(["Day", "Time Slot"]):
            if group["Course"].duplicated().any():
                score += 1

        day_course_count = {}
        for (day, slot, room, course) in timetable:
            key = (day, course)
            day_course_count[key] = day_course_count.get(key, 0) + 1
            if day_course_count[key] > 1:
                score += 5

        teacher_slot = {}
        for (day, slot, room, course) in timetable:
            teacher = teacher_map.get(course)
            if not teacher:
                continue
            key = (day, slot, teacher)
            if key in teacher_slot:
                score += 10
            else:
                teacher_slot[key] = True

        return score

    for iteration in range(num_iterations):
        all_timetables = []
        scores = []

        for ant in range(num_ants):
            timetable = []

            total_slots = num_days * slots_per_day * num_rooms
            base_quota = total_slots // len(courses)
            remainder = total_slots % len(courses)

            course_quota = {c: base_quota for c in courses}
            for i in range(remainder):
                course_quota[courses[i]] += 1

            for day in days:
                used_today = set()
                for slot in range(1, slots_per_day + 1):
                    for room in range(1, num_rooms + 1):
                        available_courses = [c for c in courses if course_quota[c] > 0 and c not in used_today]

                        if not available_courses:
                            available_courses = [c for c in courses if course_quota[c] > 0]
                            if not available_courses:
                                available_courses = courses

                        total_ph = sum(pheromone[c] for c in available_courses)
                        probs = [pheromone[c] / total_ph for c in available_courses]
                        chosen_course = random.choices(available_courses, probs)[0]

                        course_quota[chosen_course] -= 1
                        used_today.add(chosen_course)
                        timetable.append([day, slot, room, chosen_course])

            score = evaluate_timetable(timetable)
            df = pd.DataFrame(timetable, columns=["Day", "Time Slot", "Room", "Course"])
            all_timetables.append(df)
            scores.append(score)

        min_idx = scores.index(min(scores))
        if scores[min_idx] < best_score:
            best_score = scores[min_idx]
            best_timetable = all_timetables[min_idx]

        for c in pheromone:
            pheromone[c] *= (1 - evaporation_rate)
        for course in best_timetable["Course"]:
            pheromone[course] += 1.0 / (1 + best_score)

    teacher_matrix = {}
    for day in days:
        day_df = best_timetable[best_timetable["Day"] == day].copy()
        day_df["Teacher"] = day_df["Course"].map(lambda c: teacher_map.get(c, "TBD"))
        pivot_course = day_df.pivot(index="Time Slot", columns="Room", values="Course")
        pivot_teacher = day_df.pivot(index="Time Slot", columns="Room", values="Teacher")
        teacher_matrix[day] = (pivot_course, pivot_teacher)

    return best_timetable, best_score, teacher_matrix
