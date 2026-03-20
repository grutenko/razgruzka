import wx

from src.ui.icon import get_icon


class DatabaseWindow(wx.MiniFrame):
    def __init__(self, parent):
        super().__init__(parent, title="База данных разгрузки", size=wx.Size(800, 600),style=wx.DEFAULT_FRAME_STYLE | wx.RESIZE_BORDER)
        self.SetIcon(wx.Icon(get_icon("database-settings")))
        self.Bind(wx.EVT_CLOSE, self.on_close)

    def on_close(self, event):
        self.Hide()
