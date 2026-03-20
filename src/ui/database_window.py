import wx

from src.ui.icon import get_icon


class DatabaseWindow(wx.Frame):
    def __init__(self, parent):
        super().__init__(parent, title="База данных разгрузки")
        self.SetIcon(wx.Icon(get_icon("database-settings")))
