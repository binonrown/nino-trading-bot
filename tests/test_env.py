import sys
import os

# Add the project root to sys.path to allow imports from src
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from src.main import main

def test_environment_setup():
    """
    Simple test to ensure pytest is working and imports are correct.
    """
    assert True
