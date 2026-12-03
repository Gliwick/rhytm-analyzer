"""Construct the app with mocked components and no graphical display."""

from unittest.mock import Mock, patch

from rhythm.ui.app import OnsetApp


def make_app():
    with (patch("rhythm.ui.app.tk"), patch("rhythm.ui.app.ttk"),
          patch("rhythm.ui.app.SettingsPanel"), patch("rhythm.ui.app.ResultsTable")):
        app = OnsetApp(Mock(), Mock())
    app.excel_compatible.get.return_value = True
    app.only_selected.get.return_value = False
    return app
