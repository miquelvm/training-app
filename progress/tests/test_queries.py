from datetime import timedelta

from django.test import TestCase

from library.models import StyleTag
from logbook.models import NamedClimb
from logbook.tests.helpers import log_session
from planning import services as planning
from planning.tests.helpers import (
    MONDAY,
    create_exercise,
    create_program,
    create_section,
    create_session,
    plan_exercise,
)
from progress import queries

from .helpers import DAY, add_result, create_test, log_exercise

NEXT_DAY = DAY + timedelta(days=1)


class TestHistoryTests(TestCase):
    def details(self, test, side="both"):
        return [points[side].details for points in queries.test_history(test).days.values()]

    def test_percent_of_bodyweight_needs_a_bodyweight(self):
        test = create_test(show_bodyweight_percent=True)
        add_result(test, 50, bodyweight_kg=80)
        add_result(test, 50, NEXT_DAY)
        self.assertEqual(self.details(test), [["62% of bodyweight"], []])

    def test_percent_of_another_test_uses_its_latest_result_until_that_day(self):
        whole = create_test("Test max")
        part = create_test("Test endurance", percent_of=whole)
        for offset, value in [(0, 30), (2, 30), (4, 30)]:
            add_result(part, value, DAY + timedelta(days=offset))
        for offset, value in [(1, 40), (2, 60), (5, 100)]:
            add_result(whole, value, DAY + timedelta(days=offset))
        self.assertEqual(self.details(part), [[], ["50% of Test max"], ["50% of Test max"]])

    def test_percent_of_another_test_compares_the_same_hand(self):
        whole = create_test("Test max", per_hand=True)
        part = create_test("Test endurance", per_hand=True, percent_of=whole)
        for side, value in [("left", 40), ("right", 60)]:
            add_result(whole, value, side=side)
            add_result(part, 30, side=side)
        self.assertEqual(self.details(part, "left"), [["75% of Test max"]])
        self.assertEqual(self.details(part, "right"), [["50% of Test max"]])

    def test_percent_of_zero_is_left_out(self):
        whole = create_test("Test max")
        part = create_test("Test endurance", percent_of=whole)
        add_result(whole, 0)
        add_result(part, 5)
        self.assertEqual(self.details(part), [[]])

    def test_list_has_only_the_latest_day_of_active_tests(self):
        test = create_test(per_hand=True)
        create_test("Test archived", is_archived=True)
        create_test("Test unused")
        add_result(test, 40, side="left")
        for side, value in [("left", 41), ("right", 42)]:
            add_result(test, value, NEXT_DAY, side=side)
        latest = {each.name: [r.value for r in each.latest] for each in queries.tests_with_latest()}
        self.assertEqual(latest, {"Test pull": [41, 42], "Test unused": []})


class SendTests(TestCase):
    def sends(self, first=DAY, last=DAY):
        rows = queries.sends_by_grade(first, last)
        return [(row.grade, row.flashes, row.sends, row.fails) for row in rows]

    def tally(self, grade, flashes=0, sends=0, fails=0, **extra):
        entry = log_exercise(name="Test climb", kind="climbing", **extra)
        entry.tallies.create(grade=grade, flashes=flashes, sends=sends, failed_tries=fails)
        return entry.session_log

    def test_totals_add_tallies_and_named_climbs(self):
        log = self.tally(4, flashes=2, sends=1, fails=6)
        self.tally(4, flashes=1)
        for name, tries, sent in [("Flashed", 1, True), ("Worked", 3, True), ("Open", 5, False)]:
            climb = NamedClimb.objects.create(name=name, grade=4)
            log.climb_attempts.create(named_climb=climb, tries=tries, sent=sent)
        # 6 tallied, 2 before the send of "Worked" and 5 on "Open".
        self.assertEqual(self.sends(), [(4, 4, 2, 13)])

    def test_exercises_not_done_are_left_out(self):
        self.tally(4, flashes=2, done=False)
        self.tally(5, fails=2, done=None)
        self.assertEqual(self.sends(), [])

    def test_partial_logs_count(self):
        log = log_session(create_session(date=DAY), completed=False)
        self.tally(4, flashes=1, log=log)
        self.assertEqual(self.sends(), [(4, 1, 0, 0)])

    def test_grades_are_hardest_first_without_gaps(self):
        self.tally(3, flashes=1)
        self.tally(5, sends=1)
        self.tally(7)
        self.assertEqual(self.sends(), [(5, 0, 1, 0), (4, 0, 0, 0), (3, 1, 0, 0)])

    def test_a_grade_with_only_failed_tries_is_listed(self):
        self.tally(5, sends=1)
        self.tally(6, fails=3)
        self.assertEqual(self.sends(), [(6, 0, 0, 3), (5, 0, 1, 0)])

    def test_a_send_counts_on_the_day_of_its_session(self):
        week = create_program(week_counts=[2]).mesocycles.get().weeks.first()
        moved = create_session(week, day=6)
        self.tally(4, flashes=1, log=log_session(moved))
        planning_day = week.start_date + timedelta(days=8)
        type(moved).objects.filter(pk=moved.pk).update(date=planning_day)
        self.assertEqual(self.sends(week.start_date, week.end_date), [])
        self.assertEqual(self.sends(planning_day, planning_day), [(4, 1, 0, 0)])

    def test_mesocycles_have_their_dates(self):
        create_program(week_counts=[2, 1])
        dates = [(each.first_day, each.last_day) for each in queries.dated_mesocycles()]
        self.assertEqual(
            dates,
            [
                (MONDAY, MONDAY + timedelta(days=13)),
                (MONDAY + timedelta(days=14), MONDAY + timedelta(days=20)),
            ],
        )


class TrendTests(TestCase):
    def setUp(self):
        create_program(week_counts=[3, 1])
        self.mesocycle = queries.dated_mesocycles()[0]

    def log(self, days, completed=True, **values):
        log = log_session(create_session(date=MONDAY + timedelta(days=days)), completed)
        type(log).objects.filter(pk=log.pk).update(**values)
        return log

    def averages(self):
        weeks = queries.week_averages(self.mesocycle)
        return [(each.week.position, each.readiness, each.rpe) for each in weeks]

    def test_averages_use_the_values_there_are(self):
        self.log(0, readiness=2, rpe=6)
        self.log(0, rpe=9)
        self.log(6, completed=False, readiness=5)
        self.log(7)  # Nothing entered: the week is left out.
        self.log(20, rpe=4)
        self.log(21, readiness=1, rpe=1)  # Next mesocycle.
        self.assertEqual(self.averages(), [(1, 3.5, 7.5), (3, None, 4)])

    def test_a_moved_session_counts_in_the_week_it_was_done(self):
        moved = create_session(self.mesocycle.weeks.first())
        type(moved).objects.filter(pk=moved.pk).update(date=MONDAY + timedelta(days=8))
        type(log_session(moved)).objects.update(rpe=8)
        self.assertEqual(self.averages(), [(2, None, 8)])

    def climb(self, days, *styles, log=None, done=True):
        day = MONDAY + timedelta(days=days)
        entry = log_exercise(day, "Test climb", "climbing", done=done, log=log)
        entry.styles.set(StyleTag.objects.filter(name__in=styles))
        return entry.session_log

    def test_styles_count_sessions(self):
        log = self.climb(0, "Crimp", "Roof")
        self.climb(0, "Crimp", log=log)
        self.climb(1, "Crimp")
        self.climb(2)
        self.climb(3, "Slab", done=False)
        self.climb(21, "Slab")  # Next mesocycle.
        log_exercise(MONDAY)
        styles, total = queries.style_counts(self.mesocycle.first_day, self.mesocycle.last_day)
        counts = [(style.name, style.session_count) for style in styles]
        self.assertEqual(total, 3)
        self.assertEqual(counts[:2], [("Crimp", 2), ("Roof", 1)])
        self.assertEqual(len(counts), StyleTag.objects.count())
        self.assertEqual({count for _, count in counts[2:]}, {0})


class LoadTests(TestCase):
    def history(self, entry, *hold):
        history = queries.load_history(entry.exercise_id, *hold)
        return [
            {side: point.text.replace("\N{NO-BREAK SPACE}", " ") for side, point in points.items()}
            for points in history.days.values()
        ]

    def test_heaviest_set_of_each_day(self):
        entry = log_exercise()
        for number, (reps, load) in enumerate([(5, 60), (3, 65), (4, 65), (8, 50)], start=1):
            entry.sets.create(number=number, reps=reps, load_kg=load)
        entry.sets.create(number=5, reps=20)
        log_exercise(NEXT_DAY).sets.create(number=1, load_kg=62.5)
        self.assertEqual(self.history(entry), [{"both": "4 reps · 65 kg"}, {"both": "62.5 kg"}])

    def test_exercises_not_done_are_left_out(self):
        entry = log_exercise(done=False)
        entry.sets.create(number=1, load_kg=60)
        self.assertEqual(self.history(entry), [])
        self.assertEqual(queries.latest_loads(), [])

    def test_a_set_with_both_hands_counts_for_each_hand(self):
        entry = log_exercise()
        entry.sets.create(number=1, side="both", load_kg=30)
        entry.sets.create(number=2, side="left", load_kg=28)
        entry.sets.create(number=2, side="right", load_kg=32)
        self.assertEqual(self.history(entry), [{"left": "30 kg", "right": "32 kg"}])

    def test_grips_and_edges_are_separate(self):
        exercise = create_exercise("Test pull", "hang")
        holds = [("half_crimp", 20, 40), ("half_crimp", 10, 25), ("open_hand", None, 30)]
        for number, (grip, edge_mm, load) in enumerate(holds):
            section = create_section(create_session(date=DAY + timedelta(days=number)))
            planned = plan_exercise(section, exercise, grip=grip, edge_mm=edge_mm)
            entry = log_exercise(planned=planned)
            entry.sets.create(number=1, load_kg=load)
        for grip, edge_mm, load in holds:
            self.assertEqual(self.history(entry, grip, edge_mm), [{"both": f"{load} kg"}])
        latest = [(each.hold, each.load_kg) for each in queries.latest_loads()]
        self.assertEqual(
            latest, [("Half crimp · 10 mm", 25), ("Half crimp · 20 mm", 40), ("Open hand", 30)]
        )

    def test_list_has_the_latest_day_not_the_heaviest(self):
        log_exercise().sets.create(number=1, load_kg=80)
        log_exercise(NEXT_DAY).sets.create(number=1, load_kg=60)
        self.assertEqual([each.load_kg for each in queries.latest_loads()], [60])


class SessionCountTests(TestCase):
    def test_counts_follow_the_plan(self):
        program = create_program(week_counts=[1, 2])
        first, second = program.mesocycles.all()
        week = first.weeks.get()
        log_session(create_session(week, 0))
        log_session(create_session(week, 1), completed=False)
        planning.skip_session(create_session(week, 2))
        outdoor = planning.replace_with_outdoor(create_session(week, 3))
        log_session(outdoor)
        log_session(create_session(date=week.start_date))  # One-off
        create_session(second.weeks.first())

        mesocycles, current, weeks = queries.session_counts(program, week.start_date)
        found = [(c.name, c.total, c.completed, c.skipped, c.replaced) for c in mesocycles]
        self.assertEqual(found, [("Block 1", 4, 1, 1, 1), ("Block 2", 1, 0, 0, 0)])
        self.assertEqual((current, [c.name for c in weeks]), ("Block 1", ["Week 1"]))

    def test_weeks_only_show_during_the_program(self):
        program = create_program(week_counts=[1])
        create_session(program.mesocycles.get().weeks.get())
        _, current, weeks = queries.session_counts(program, DAY)
        self.assertEqual((current, weeks), ("", []))


class NoteSearchTests(TestCase):
    def log(self, title, day=DAY, completed=True, **values):
        log = log_session(create_session(date=day, title=title), completed)
        for name, value in values.items():
            setattr(log, name, value)
        log.save()
        return log

    def add_exercise(self, log, name, notes, done=True):
        each = log_exercise(name=name, log=log, done=done)
        each.notes = notes
        each.save()

    def find(self, text="", outcome=""):
        search = queries.NoteSearch(text.split(), outcome)
        return [(each.title, each.notes) for each in search.load(search.keys())]

    def test_finds_notes_of_sessions_exercises_and_tests(self):
        log = self.log("Session", notes="Skin was fine")
        self.add_exercise(log, "Test lift", "Skin hurt")
        add_result(create_test(), 50, notes="Bad skin")
        self.assertEqual(
            self.find("SKIN"),
            [
                ("Session", [("", "Skin was fine"), ("Test lift", "Skin hurt")]),
                ("Test pull", [("", "Bad skin")]),
            ],
        )

    def test_every_word_must_be_in_the_same_note(self):
        log = self.log("Apart", notes="Split")
        self.add_exercise(log, "Test lift", "Skin")
        self.log("Together", NEXT_DAY, notes="Skin has split")
        self.assertEqual(self.find("split skin"), [("Together", [("", "Skin has split")])])

    def test_only_matching_notes_of_a_session_are_shown(self):
        log = self.log("Session", notes="Slept well")
        self.add_exercise(log, "Test lift", "Heavy")
        self.add_exercise(log, "Test row", "Easy")
        self.assertEqual(self.find("heavy"), [("Session", [("Test lift", "Heavy")])])
        self.assertEqual(self.find("slept"), [("Session", [("", "Slept well")])])

    def test_exercise_and_test_names_match_but_session_titles_do_not(self):
        log = self.log("Pull day", notes="Fine")
        self.add_exercise(log, "Pull-up", "Heavy")
        self.add_exercise(log, "Pull-down", "")
        add_result(create_test("Max pull"), 50, notes="Close")
        self.assertEqual(
            self.find("pull"),
            [("Pull day", [("Pull-up", "Heavy")]), ("Max pull", [("", "Close")])],
        )

    def test_unfinished_logs_and_exercises_not_done_are_found(self):
        log = self.log("Session", completed=False, outcome="")
        self.add_exercise(log, "Test lift", "No time", done=False)
        self.assertEqual(self.find("time"), [("Session", [("Test lift", "No time")])])

    def test_every_injury_is_listed_even_without_a_note(self):
        self.log("No details", outcome="injured")
        self.log("Finger", NEXT_DAY, outcome="injured", injury_area="Finger")
        self.log("Fine", notes="Fine")
        self.assertEqual(self.find(outcome="injured"), [("Finger", []), ("No details", [])])
        self.assertEqual(self.find("finger", "injured"), [("Finger", [])])
        self.assertEqual(self.find("finger"), [("Finger", [])])

    def test_outcome_filter_uses_the_session_and_leaves_out_tests(self):
        for outcome in ("great", "ok", "bad"):
            log = self.log(outcome, outcome=outcome)
            self.add_exercise(log, "Test lift", "Noted")
        self.log("Without a note", outcome="bad")
        add_result(create_test(), 50, notes="Noted")
        for outcome in ("great", "ok", "bad"):
            with self.subTest(outcome):
                self.assertEqual(self.find(outcome=outcome), [(outcome, [("Test lift", "Noted")])])

    def test_both_hands_of_a_test_are_one_result(self):
        test = create_test(per_hand=True)
        for side in ("left", "right"):
            add_result(test, 50, side=side, notes="Cold hands")
        self.assertEqual(self.find("cold"), [("Test pull", [("", "Cold hands")])])

    def test_newest_day_first(self):
        test = create_test()
        for offset in (1, 0, 2):
            add_result(test, 50, DAY + timedelta(days=offset), notes=str(offset))
        self.assertEqual([notes[0][1] for _, notes in self.find()], ["2", "1", "0"])
