from decimal import Decimal, ROUND_HALF_UP

from .models import GradeSheet, Result

ZERO = Decimal(0)


def round_grade(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def result_grade(paper, status, marks, observation, bands):
    if status == Result.Status.RATED:
        point = Decimal(observation["point"]) if observation["passed"] else ZERO
        return observation["label"], point, observation["passed"]
    score = marks or ZERO
    if status == Result.Status.ABSENT or (marks is not None and score < paper.pass_marks):
        return "F", ZERO, False
    band = next(band for band in bands if score * 100 >= band.min_percent * paper.max_marks)
    return band.letter, band.point, True


def entry_result(sheet, entry):
    if entry.absent:
        return Result.Status.ABSENT, None, {}
    if sheet.mode == GradeSheet.Mode.RATING:
        rating = next(item for item in sheet.criteria if item["label"] == entry.rating)
        return Result.Status.RATED, None, rating
    return Result.Status.SCORED, sum((Decimal(mark) for mark in entry.marks), ZERO), {}


def missing_criteria(sheet, entry):
    if entry and entry.absent:
        return []
    if sheet.mode == GradeSheet.Mode.RATING:
        return [] if entry and entry.rating else ["Observation rating"]
    marks = entry.marks if entry else []
    return [
        item["label"] for index, item in enumerate(sheet.criteria)
        if index >= len(marks) or marks[index] is None
    ]
