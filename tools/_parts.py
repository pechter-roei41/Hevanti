"""The program is being divided into files: live_transcribe.py and its parts, hevanti_*.py beside it (hevanti_mcp.py is a program of its own).
For the tests only:
  whole(L)   a stand-in that a test puts in live_transcribe (L.log = ...) is put in every part that has the name too. Without it the part goes
             on with the real one, and the test checks nothing or fails. Called once, right after the import.
  source()   the text of all of them, for a test that looks for something in the code, wherever it is."""
import builtins
import glob
import os
import sys
import types

PROGRAM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "System", "Program")
NOT_PARTS = ("hevanti_mcp",)
MAC_ONLY = "hevanti_mac"   # loaded on a Mac only, and not in the Windows packages (tools/test_mac.py checks it)


def names(program=PROGRAM):
    """The parts' module names, in order."""
    found = (os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(glob.escape(program), "hevanti_*.py")))
    return sorted(n for n in found if n not in NOT_PARTS and n != MAC_ONLY)


def source(program=PROGRAM):
    text = []
    for n in ["live_transcribe"] + names(program):
        with open(os.path.join(program, n + ".py"), encoding="utf-8") as f:
            text.append(f.read())
    return "\n".join(text)


class _Whole(types.ModuleType):
    def _loaded(self):
        return [sys.modules[n] for n in names(os.path.dirname(os.path.abspath(self.__file__))) if n in sys.modules]

    def __setattr__(self, name, value):
        super().__setattr__(name, value)
        for part in self._loaded():
            if name in vars(part) or hasattr(builtins, name):   # (L.open = ...: a name of Python itself is not among the part's names)
                setattr(part, name, value)

    def __delattr__(self, name):
        """del L.open: the real one again, in the parts too."""
        super().__delattr__(name)
        for part in self._loaded():
            if name in vars(part) and hasattr(builtins, name):
                delattr(part, name)


def whole(module):
    module.__class__ = _Whole
    return module
