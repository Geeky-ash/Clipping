# Wrapper to invoke whop_studio using PeakCut's Python 3.12 venv (with ffmpeg, PIL, numpy, sherpa-onnx)
$env:PYTHONPATH = "e:\Clipping"
& "e:\Clipping\peakcut\.venv\Scripts\python.exe" -m whop_studio.cli @args
