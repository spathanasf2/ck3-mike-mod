import unittest

from tools.families import validate


A, B, C = "1300000001", "1300000002", "1300000003"


def person(name, born="1800.1.1", died="1870.1.1", extra=""):
    return f"""
        name = "{name}"
        {born} = {{ birth = yes }}
        {died} = {{
            death = yes
        }}
        {extra}
    """


class FamilyChecks(unittest.TestCase):
    def assert_error(self, people, message):
        self.assertIn(message, "\n".join(validate(people)))

    def test_posthumous_child_and_same_day_death(self):
        people = {
            A: person("Karl", died="1829.10.1", extra=f"1825.1.1 = {{ add_spouse = {B} }}"),
            B: person("Sophie", extra=f'female=yes 1825.01.01={{name="New name" add_spouse={A}}}'),
            C: person("Child", "1830.1.1", "1830.1.1", f"father={A} mother={B}"),
        }
        self.assertEqual([], validate(people))

    def test_invalid_dates_and_inverted_lifespan(self):
        self.assert_error({A: person("A", "1900.2.29")}, "invalid birth date")
        self.assert_error({A: person("A", died="1790.1.1")}, "death before birth")
        self.assert_error({A: person("A", extra=f"add_spouse={B}")}, "invalid add_spouse date")

    def test_missing_and_self_references(self):
        for target in (A, B):
            for field in ("father", "mother", "add_spouse", "remove_spouse"):
                with self.subTest(target=target, field=field):
                    extra = f"1820.1.1={{ {field}={target} }}"
                    self.assert_error({A: person("A", extra=extra)}, f"{field} is self or missing")

    def test_parent_age_gender_and_death(self):
        for role, born, died, message in [
            ("mother", "1831.1.1", "1880.1.1", "born after child"),
            ("father", "1820.1.1", "1880.1.1", "implausible age"),
            ("mother", "1765.1.1", "1840.1.1", "implausible age"),
            ("father", "1730.1.1", "1840.1.1", "implausible age"),
            ("mother", "1800.1.1", "1829.12.31", "1 day after"),
            ("father", "1800.1.1", "1828.1.1", "days after"),
        ]:
            with self.subTest(role=role, born=born, died=died):
                parent = person("A", born, died, "female=yes" if role == "mother" else "")
                self.assert_error({A: parent, B: person("B", "1830.1.1", extra=f"{role}={A}")}, message)
        self.assert_error({A: person("A"), B: person("B", extra=f"mother={A}")}, "gender")

    def test_spouse_as_parent_in_reverse_direction(self):
        people = {
            A: person("Franz", extra=f"mother={B}"),
            B: person("Sophie", "1805.1.1", extra=f"female=yes 1824.11.4={{add_spouse={A}}}"),
        }
        self.assert_error(people, "parent/child and spouses")

    def test_multiple_parent_fields_and_cycle(self):
        self.assert_error({A: person("A", extra=f"father={B} father={C}")}, "multiple father")
        self.assert_error({A: person("A", extra=f"father={B} mother={B}")}, "same father and mother")
        self.assert_error({
            A: person("A", extra=f"father={B}"),
            B: person("B", extra=f"father={C}"),
            C: person("C", extra=f"father={A}"),
        }, "parent cycle")

    def test_title_suffix_duplicate(self):
        self.assert_error({
            A: person("Louise of Hesse-Kassel"),
            B: person("Louise of Hesse-Kassel, Queen of Denmark"),
        }, "duplicate identity")

    def test_marriage_timeline(self):
        add = f"1820.1.1={{add_spouse={B}}}"
        remove = f"1821.1.1={{remove_spouse={B}}}"
        for extra, message in [
            (remove, "inconsistent remove_spouse"),
            (add + add.replace(".1.1", ".01.01"), "duplicate spouse"),
            (add.replace("1820", "1871"), "invalid add_spouse date"),
            (add.replace("1820", "1805"), "invalid add_spouse date"),
        ]:
            with self.subTest(extra=extra):
                self.assert_error({A: person("A", extra=extra), B: person("B")}, message)
        self.assertEqual([], validate({A: person("A", extra=remove + add), B: person("B")}))
