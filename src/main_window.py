from __future__ import annotations

from pathlib import Path

import wx

from src.config import APP_NAME, DEFAULT_OUTPUT_DIR
from src.index_window import IndexWindow
from src.indexing.searcher import SearchResult, TantivySearcher


class MainWindow(wx.Frame):
    def __init__(self) -> None:
        super().__init__(parent=None, title=APP_NAME, size=(900, 680))
        self.index_window: IndexWindow | None = None
        self._build_ui()
        self.Centre()

    def _build_ui(self) -> None:
        panel = wx.Panel(self)
        root_sizer = wx.BoxSizer(wx.VERTICAL)

        search_sizer = wx.BoxSizer(wx.HORIZONTAL)
        search_label = wx.StaticText(panel, label="Search:")
        self.search_input = wx.TextCtrl(panel, style=wx.TE_PROCESS_ENTER)
        self.search_input.Bind(wx.EVT_TEXT_ENTER, self.on_search)
        search_button = wx.Button(panel, label="Search")
        search_button.Bind(wx.EVT_BUTTON, self.on_search)
        search_sizer.Add(search_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        search_sizer.Add(self.search_input, 1, wx.EXPAND | wx.RIGHT, 8)
        search_sizer.Add(search_button, 0)

        index_sizer = wx.BoxSizer(wx.HORIZONTAL)
        index_label = wx.StaticText(panel, label="Index Output Directory:")
        self.output_input = wx.TextCtrl(panel, value=str(DEFAULT_OUTPUT_DIR))
        browse_button = wx.Button(panel, label="Browse...")
        browse_button.Bind(wx.EVT_BUTTON, self.on_browse)
        open_index_button = wx.Button(panel, label="Open Index Window")
        open_index_button.Bind(wx.EVT_BUTTON, self.on_open_index_window)
        index_sizer.Add(index_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        index_sizer.Add(self.output_input, 1, wx.EXPAND | wx.RIGHT, 8)
        index_sizer.Add(browse_button, 0, wx.RIGHT, 8)
        index_sizer.Add(open_index_button, 0)

        self.status_label = wx.StaticText(panel, label="Build an index first, then search Readwise highlights here.")
        self.results_output = wx.TextCtrl(panel, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL)

        root_sizer.Add(search_sizer, 0, wx.ALL | wx.EXPAND, 12)
        root_sizer.Add(index_sizer, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 12)
        root_sizer.Add(self.status_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 12)
        root_sizer.Add(wx.StaticText(panel, label="Results:"), 0, wx.LEFT | wx.RIGHT, 12)
        root_sizer.Add(self.results_output, 1, wx.ALL | wx.EXPAND, 12)

        panel.SetSizer(root_sizer)

    def on_browse(self, _event: wx.CommandEvent) -> None:
        with wx.DirDialog(
            self,
            "Choose index output directory",
            defaultPath=self.output_input.GetValue() or str(DEFAULT_OUTPUT_DIR),
            style=wx.DD_DEFAULT_STYLE | wx.DD_DIR_MUST_EXIST,
        ) as dialog:
            if dialog.ShowModal() == wx.ID_OK:
                self.output_input.SetValue(dialog.GetPath())

    def on_open_index_window(self, _event: wx.CommandEvent) -> None:
        if self.index_window and self.index_window.IsShown():
            self.index_window.Raise()
            return

        self.index_window = IndexWindow(parent=self)
        self.index_window.output_input.SetValue(self.output_input.GetValue())
        self.index_window.Bind(wx.EVT_CLOSE, self.on_index_window_close)
        self.index_window.Show()

    def on_index_window_close(self, event: wx.CloseEvent) -> None:
        self.index_window = None
        event.Skip()

    def on_search(self, _event: wx.CommandEvent) -> None:
        query_text = self.search_input.GetValue().strip()
        output_dir_text = self.output_input.GetValue().strip()

        if not query_text:
            wx.MessageBox("Please enter a search query.", "Missing Query", wx.OK | wx.ICON_WARNING)
            return
        if not output_dir_text:
            wx.MessageBox("Please choose the index output directory.", "Missing Index Directory", wx.OK | wx.ICON_WARNING)
            return

        index_dir = Path(output_dir_text) / "tantivy_index"
        if not index_dir.exists():
            message = "Index not found. Please open the Index Window and build the index first."
            self.status_label.SetLabel(message)
            self.results_output.SetValue(message)
            return

        try:
            searcher = TantivySearcher(index_dir)
            results = searcher.search(query_text, limit=20)
        except Exception as exc:  # noqa: BLE001 - show UI-friendly search failures.
            message = f"Search failed: {exc}"
            self.status_label.SetLabel(message)
            self.results_output.SetValue(message)
            return

        self.status_label.SetLabel(f"Found {len(results)} result(s) for: {query_text}")
        self.results_output.SetValue(self._format_results(results))

    @staticmethod
    def _format_results(results: list[SearchResult]) -> str:
        if not results:
            return "No results found."

        chunks: list[str] = []
        for index, result in enumerate(results, start=1):
            chunks.append(
                "\n".join(
                    [
                        f"Result #{index}",
                        f"Score: {result.score:.4f}",
                        f"doc_id: {result.doc_id if result.doc_id is not None else ''}",
                        f"external_id: {result.external_id}",
                        f"Title: {result.title}",
                        f"Author: {result.author}",
                        f"URL: {result.url}",
                        "Preview:",
                        result.content_preview,
                        "-" * 80,
                    ]
                )
            )
        return "\n".join(chunks)


def main() -> None:
    app = wx.App(False)
    frame = MainWindow()
    frame.Show()
    app.MainLoop()
