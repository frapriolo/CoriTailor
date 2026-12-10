import sys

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
