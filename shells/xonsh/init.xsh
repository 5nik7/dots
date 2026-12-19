# Compatibility entry for an already installed standalone Xonsh bootstrap.
from pathlib import Path as _DotsPath
source @(str(_DotsPath(__file__).resolve().with_name('.xonshrc')))
