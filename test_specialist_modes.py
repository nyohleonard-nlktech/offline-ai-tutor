"""Tests for Nyoh's offline specialist-mode registry."""
import unittest
from specialist_modes import DEFAULT_MODE, SPECIALIST_MODES, mode_instruction, mode_names

class SpecialistModeTests(unittest.TestCase):
    def test_registry_has_unique_names_and_many_specialisms(self):
        self.assertGreaterEqual(len(SPECIALIST_MODES), 18)
        self.assertEqual(len({v[0] for v in SPECIALIST_MODES.values()}), len(SPECIALIST_MODES))

    def test_default_mode_is_professor(self):
        self.assertEqual(DEFAULT_MODE, "professor")
        self.assertIn("Professor", mode_instruction(DEFAULT_MODE))

    def test_each_mode_has_a_specific_instruction(self):
        for key, (name, instruction) in SPECIALIST_MODES.items():
            with self.subTest(mode=key):
                self.assertIn(name, mode_instruction(key))
                self.assertGreater(len(instruction), 40)

    def test_unknown_mode_falls_back_safely(self):
        self.assertIn("Professor", mode_instruction("not-a-real-mode"))

    def test_mode_names_are_ui_ready(self):
        names = mode_names()
        self.assertEqual(names[0], {"key": "professor", "name": "Professor"})

if __name__ == "__main__":
    unittest.main()
