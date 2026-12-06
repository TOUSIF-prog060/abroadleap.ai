"""Regression gate for the teacher's understanding: the 1,430-case corpus and the 387-case held-out set
(see eval_teacher.py for the full report and failure list)."""
import eval_teacher
import teacher_corpus
import teacher_heldout


def _score(client, cases):
    fails = [(c.turns, info) for c in cases for ok, info in [eval_teacher.run_case(client, c)] if not ok]
    return 1 - len(fails) / len(cases), fails[:10]


def test_teacher_understands_the_corpus(client):
    score, fails = _score(client, teacher_corpus.build())
    assert score >= 0.98, fails


def test_teacher_generalises_to_held_out_phrasings(client):
    score, fails = _score(client, teacher_heldout.build())
    assert score >= 0.95, fails
