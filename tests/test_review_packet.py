import tempfile
import unittest
from pathlib import Path

from causal_agent.review_packet import render_review_packet
from causal_agent.workflow import run_demo_study, write_study_suite


class ReviewPacketTest(unittest.TestCase):
    def test_review_packet_contains_reviewer_sections(self):
        result = run_demo_study(data_structure="experiment")
        packet = render_review_packet(result)
        self.assertIn("# Causal Study Review Packet", packet)
        self.assertIn("## Executive Summary", packet)
        self.assertIn("## Causal Design", packet)
        self.assertIn("## Data And ABT", packet)
        self.assertIn("## Diagnostics And Gates", packet)
        self.assertIn("## Reviewer Checklist", packet)
        self.assertIn("Post-Estimation Follow-Up", packet)

    def test_write_study_suite_writes_review_packets(self):
        result = run_demo_study(data_structure="experiment")
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            write_study_suite([result], output_dir)
            packet_path = output_dir / "experiment_review_packet.md"
            demo_packet_path = output_dir / "demo_review_packet.md"
            self.assertTrue(packet_path.exists())
            self.assertFalse(demo_packet_path.exists())
            self.assertIn("Reviewer Checklist", packet_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
