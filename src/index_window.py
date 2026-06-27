from __future__ import annotations

import threading
from pathlib import Path

import wx

from src.config import DEFAULT_OUTPUT_DIR
from src.index_worker import IndexWorker, WorkerEvent


class IndexWindow(wx.Frame):
    def __init__(self, parent: wx.Window | None = None) -> None:
        super().__init__(parent=parent, title="Build Readwise Index", size=(820, 620))
        self.worker_thread: threading.Thread | None = None
        self._build_ui()
        self.CentreOnParent() if parent else self.Centre()

    def _build_ui(self) -> None:
        panel = wx.Panel(self)
        root_sizer = wx.BoxSizer(wx.VERTICAL)

        form_sizer = wx.FlexGridSizer(rows=2, cols=3, vgap=10, hgap=8)
        form_sizer.AddGrowableCol(1, 1)

        token_label = wx.StaticText(panel, label="Readwise API Token:")
        self.token_input = wx.TextCtrl(panel, style=wx.TE_PASSWORD)
        token_help = wx.StaticText(panel, label="Token from readwise.io/access_token")
        form_sizer.Add(token_label, 0, wx.ALIGN_CENTER_VERTICAL)
        form_sizer.Add(self.token_input, 1, wx.EXPAND)
        form_sizer.Add(token_help, 0, wx.ALIGN_CENTER_VERTICAL)

        output_label = wx.StaticText(panel, label="Output Directory:")
        self.output_input = wx.TextCtrl(panel, value=str(DEFAULT_OUTPUT_DIR))
        browse_button = wx.Button(panel, label="Browse...")
        browse_button.Bind(wx.EVT_BUTTON, self.on_browse)
        form_sizer.Add(output_label, 0, wx.ALIGN_CENTER_VERTICAL)
        form_sizer.Add(self.output_input, 1, wx.EXPAND)
        form_sizer.Add(browse_button, 0)

        self.start_button = wx.Button(panel, label="Start Indexing")
        self.start_button.Bind(wx.EVT_BUTTON, self.on_start)

        self.progress = wx.Gauge(panel, range=100, style=wx.GA_HORIZONTAL)
        self.status_label = wx.StaticText(panel, label="Ready.")
        self.count_label = wx.StaticText(panel, label="Indexed Documents: 0")
        self.log_output = wx.TextCtrl(panel, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL)

        root_sizer.Add(form_sizer, 0, wx.ALL | wx.EXPAND, 12)
        root_sizer.Add(self.start_button, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        root_sizer.Add(self.progress, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 12)
        root_sizer.Add(self.status_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 12)
        root_sizer.Add(self.count_label, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 12)
        root_sizer.Add(wx.StaticText(panel, label="Log:"), 0, wx.LEFT | wx.RIGHT, 12)
        root_sizer.Add(self.log_output, 1, wx.ALL | wx.EXPAND, 12)

        panel.SetSizer(root_sizer)

    def on_browse(self, _event: wx.CommandEvent) -> None:
        with wx.DirDialog(
            self,
            "Choose output directory",
            defaultPath=self.output_input.GetValue() or str(DEFAULT_OUTPUT_DIR),
            style=wx.DD_DEFAULT_STYLE | wx.DD_DIR_MUST_EXIST,
        ) as dialog:
            if dialog.ShowModal() == wx.ID_OK:
                self.output_input.SetValue(dialog.GetPath())

    def on_start(self, _event: wx.CommandEvent) -> None:
        token = self.token_input.GetValue().strip()
        output_dir_text = self.output_input.GetValue().strip()

        if not token:
            wx.MessageBox("Please enter your Readwise API token.", "Missing Token", wx.OK | wx.ICON_WARNING)
            return
        if not output_dir_text:
            wx.MessageBox("Please choose an output directory.", "Missing Output Directory", wx.OK | wx.ICON_WARNING)
            return
        if "onedrive" in output_dir_text.lower():
            choice = wx.MessageBox(
                "The selected output directory appears to be inside OneDrive. "
                "Tantivy can fail if OneDrive locks index files while indexing.\n\n"
                "It is safer to choose a local folder such as C:\\readwise_index.\n\n"
                "Do you want to continue anyway?",
                "OneDrive Output Directory Warning",
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
            )
            if choice != wx.YES:
                return

        self.start_button.Disable()
        self.progress.SetValue(0)
        self.count_label.SetLabel("Indexed Documents: 0")
        self.log_output.Clear()
        self._append_log("Starting worker thread...")

        worker = IndexWorker(token, Path(output_dir_text), self._post_worker_event)
        self.worker_thread = threading.Thread(target=worker.run, daemon=True)
        self.worker_thread.start()

    def _post_worker_event(self, event: WorkerEvent) -> None:
        wx.CallAfter(self._handle_worker_event, event)

    def _handle_worker_event(self, event: WorkerEvent) -> None:
        event_type = event.get("type", "status")
        message = event.get("message", "")
        if message:
            self.status_label.SetLabel(message.splitlines()[0])
            self._append_log(message)

        indexed_count = event.get("indexed_count")
        total_count = event.get("total_count")
        if indexed_count is not None:
            self.count_label.SetLabel(f"Indexed Documents: {indexed_count}")
        if indexed_count is not None and total_count:
            percent = int((indexed_count / total_count) * 100) if total_count > 0 else 100
            self.progress.SetValue(max(0, min(100, percent)))

        if event_type == "done":
            self.progress.SetValue(100)
            self.start_button.Enable()
            wx.MessageBox(message or "Indexing completed.", "Done", wx.OK | wx.ICON_INFORMATION)
        elif event_type == "error":
            self.start_button.Enable()
            wx.MessageBox(message or "Indexing failed.", "Error", wx.OK | wx.ICON_ERROR)

    def _append_log(self, message: str) -> None:
        self.log_output.AppendText(message.rstrip() + "\n")
