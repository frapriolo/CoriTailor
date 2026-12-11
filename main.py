import os
import sys

if sys.stdout is None or sys.stderr is None:
    # app con finestra (Windows): senza console; la prova automatica puo' scrivere su file
    _out = os.environ.get("CORITAILOR_LOG_OUT")
    _f = open(_out, "a", encoding="utf-8") if _out else open(os.devnull, "w")
    sys.stdout = sys.stdout or _f
    sys.stderr = sys.stderr or _f

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--cli":
        from coritailor.cli import main
        main(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        # prova automatica dell'app compilata: apre la finestra e la chiude
        from PySide6.QtWidgets import QApplication
        from coritailor.gui import MainWindow, app_palette, load_fonts
        app = QApplication([])
        app.setPalette(app_palette())
        load_fonts()
        w = MainWindow()
        w.show()
        app.processEvents()
        w.show_page("voci")
        app.processEvents()
        print("SELFTEST OK", w.windowTitle())
        w.close()
    else:
        from coritailor.gui import run
        sys.exit(run())
