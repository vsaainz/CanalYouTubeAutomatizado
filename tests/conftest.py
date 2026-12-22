import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

def pytest_configure(config):
    config.addinivalue_line("markers", "lento: tests que usan GPU, ffmpeg o tardan")
