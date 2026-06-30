import unittest
import sys
import os

# Insert backend directory in python path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.services.parser import parse_upload_file
from app.services.scorer import normalize_academic_score, calculate_composite_score
from app.services.security import encrypt_string, decrypt_string
from app.services.github import extract_github_username
from app.services.resume import normalize_drive_link

class TestParserService(unittest.TestCase):
    def test_parse_candidate_response(self):
        # Create a simple mock CSV representing Candidate Response
        csv_data = (
            "s_no,name,email,college,branch,cgpa,best_ai_project,research_work,github,resume\n"
            "1,Alice,alice@example.com,MIT,CS,9.5,CNN Project,Transformer Research,https://github.com/alice,https://drive.google.com/file/d/123/view\n"
        ).encode('utf-8')
        
        detected_type, records = parse_upload_file(csv_data, "candidates.csv")
        self.assertEqual(detected_type, "candidate_response")
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]['name'], "Alice")
        self.assertEqual(records[0]['email'], "alice@example.com")
        self.assertEqual(records[0]['github'], "https://github.com/alice")

    def test_parse_test_result(self):
        # Create a simple mock CSV representing Test Scores
        csv_data = (
            "s_no,name,email,college,branch,cgpa,test_la,test_code\n"
            "1,Alice,alice@example.com,MIT,CS,9.5,80,90\n"
        ).encode('utf-8')
        
        detected_type, records = parse_upload_file(csv_data, "test_scores.csv")
        self.assertEqual(detected_type, "test_result")
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]['test_la'], 80.0)
        self.assertEqual(records[0]['test_code'], 90.0)


class TestScorerService(unittest.TestCase):
    def test_academic_normalization_10_scale(self):
        self.assertEqual(normalize_academic_score(10.0), 100.0)
        self.assertEqual(normalize_academic_score(8.5), 85.0)
        
    def test_academic_normalization_4_scale(self):
        self.assertEqual(normalize_academic_score(4.0), 100.0)
        self.assertEqual(normalize_academic_score(3.0), 75.0)
        
    def test_academic_normalization_percentage(self):
        self.assertEqual(normalize_academic_score(85.0), 85.0)
        self.assertEqual(normalize_academic_score(None), 0.0)

    def test_composite_score(self):
        # Formula: 30% JD Relevance + 20% Project Quality + 20% GitHub Technical + 10% Academic + 20% Test Performance
        # Test Performance: 40% LA + 60% Code
        # If all components are 100:
        score = calculate_composite_score(
            jd_relevance=100.0,
            project_quality=100.0,
            github_technical=100.0,
            cgpa=10.0,            # Normalizes to 100
            test_la=100.0,
            test_code=100.0
        )
        self.assertEqual(score, 100.0)

        # Mixed scores test:
        # JD = 80 (30% -> 24)
        # Proj = 70 (20% -> 14)
        # Git = 90 (20% -> 18)
        # CGPA = 8.0 (10% -> 8.0)
        # Test: LA = 50, Code = 100 (Perf = 40%*50 + 60%*100 = 80; Weight 20% -> 16)
        # Total = 24 + 14 + 18 + 8 + 16 = 80.0
        score = calculate_composite_score(
            jd_relevance=80.0,
            project_quality=70.0,
            github_technical=90.0,
            cgpa=8.0,
            test_la=50.0,
            test_code=100.0
        )
        self.assertEqual(score, 80.0)


class TestSecurityService(unittest.TestCase):
    def test_encryption_decryption(self):
        original = "SecretSMTPPassword123"
        encrypted = encrypt_string(original)
        self.assertNotEqual(original, encrypted)
        decrypted = decrypt_string(encrypted)
        self.assertEqual(original, decrypted)


class TestGitHubService(unittest.TestCase):
    def test_username_extraction(self):
        self.assertEqual(extract_github_username("https://github.com/octocat"), "octocat")
        self.assertEqual(extract_github_username("http://github.com/john-doe/"), "john-doe")
        self.assertEqual(extract_github_username("github.com/alice_bob"), "alice_bob")
        self.assertEqual(extract_github_username(None), None)


class TestResumeService(unittest.TestCase):
    def test_google_drive_normalization(self):
        drive_link = "https://drive.google.com/file/d/1VEOj44Qi5liZNS_ajILqbC-JMwza7Mic/view?usp=sharing"
        normalized = normalize_drive_link(drive_link)
        self.assertEqual(
            normalized, 
            "https://drive.google.com/uc?export=download&id=1VEOj44Qi5liZNS_ajILqbC-JMwza7Mic"
        )

        another_link = "https://drive.google.com/open?id=1VEOj44Qi5liZNS_ajILqbC-JMwza7Mic"
        normalized = normalize_drive_link(another_link)
        self.assertEqual(
            normalized, 
            "https://drive.google.com/uc?export=download&id=1VEOj44Qi5liZNS_ajILqbC-JMwza7Mic"
        )


if __name__ == "__main__":
    unittest.main()
