"""The school stage and year, as numbers with their words in one place."""
from center import labels

# 1 ابتدائي، 2 إعدادي، 3 ثانوي - the words come from center/labels.json
SCHOOL_STAGE_CHOICES = labels.choices("school_stage")
SCHOOL_STAGE_CODES = {1: "primary", 2: "prep", 3: "secondary"}
SCHOOL_STAGE_NUMBERS = {code: number for number, code in SCHOOL_STAGE_CODES.items()}

# A year only means something inside its stage: 1-6 in primary, 1-3 in the rest.
def stage_values():
    """The value each stage is posted as: the word the app and the pages use."""
    return [(SCHOOL_STAGE_CODES[number], label) for number, label in SCHOOL_STAGE_CHOICES]


_GRADE_LABELS = dict(labels.choices("school_grade"))
SCHOOL_GRADES = {
    1: [(number, f"{_GRADE_LABELS[number]} الابتدائي") for number in range(1, 7)],
    2: [(number, f"{_GRADE_LABELS[number]} الإعدادي") for number in range(1, 4)],
    3: [(number, f"{_GRADE_LABELS[number]} الثانوي") for number in range(1, 4)],
}
