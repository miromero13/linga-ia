"""Generated fit on submitted pairs; this is NOT held-out quality validation."""
import unicodedata


def normalized_translation(text: str) -> str:
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split()).strip(' .,!?:;¿¡')


def evaluate_fit(rows, translate, progress=None):
    matched = 0
    mismatches = []
    for index, row in enumerate(rows):
        generated = translate(row['source_text'], row['source_language'])
        if normalized_translation(generated) == normalized_translation(row['target_text']):
            matched += 1
        elif len(mismatches) < 5:
            mismatches.append(dict(id=row['id'], expected=row['target_text'], generated=generated))
        if progress:
            progress(index + 1, len(rows))
    return dict(matched=matched, total=len(rows), accuracy=matched / len(rows), mismatches=mismatches)


class TrainingQualityError(RuntimeError):
    def __init__(self, quality):
        self.quality = quality
        super().__init__(f"The model did not learn all submitted pairs ({quality['matched']}/{quality['total']} generated matches). The previous active model was preserved.")
