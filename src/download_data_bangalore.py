"""Compatibility entrypoint; original source lives under archive/original/src."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.data.download import main
if __name__=="__main__":main()
