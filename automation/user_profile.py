"""Contributor profile. These preferences affect ranking only, never search scope."""
from modules.issue_finder import SkillProfile

MY_SKILLS = SkillProfile(
    languages=[
        "Python", "C", "JavaScript", "Verilog", "MATLAB", "Embedded C",
    ],
    preferred_areas=[
        "embedded systems", "FPGA", "RTL design", "VLSI",
        "PCB design", "signal processing", "automation",
        "hardware", "digital electronics",
    ],
    # Add interests here when you want them to receive a ranking boost.
    # Leaving this empty does NOT exclude unfamiliar domains or technologies.
    learning_interests=[],
)
