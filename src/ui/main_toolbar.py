import wx

from src.ui.icon import get_icon

ID_DATABASE_WINDOW = wx.ID_HIGHEST + 120

class MainToolbar(wx.ToolBar):
    def __init__(self, parent):
        super().__init__(parent)
        self.AddTool(wx.ID_SAVE, "Сохранить", get_icon("save"))
        self.AddTool(wx.ID_OPEN, "Открыть", get_icon("folder-open"))
        self.AddTool(wx.ID_FIND, "Искать", get_icon("file-search"))
        self.AddSeparator()
        self.AddTool(wx.ID_COPY, "Копировать", get_icon("copy"))
        self.AddTool(wx.ID_CUT, "Вырезать", get_icon("cut"))
        self.AddTool(wx.ID_PASTE, "Вставить", get_icon("paste"))
        self.AddSeparator()
        self.AddTool(wx.ID_UNDO, "Отменить", get_icon("undo"))
        self.AddTool(wx.ID_REDO, "Вернуть", get_icon("redo"))
        self.AddSeparator()
        self.AddTool(ID_DATABASE_WINDOW, "База данных", get_icon("database-settings"))
        self.AddSeparator()
        self.AddCheckTool(wx.ID_APPLY, "Рассчитать", get_icon("fx@32"))
        self.AddStretchableSpace()
        self.EnableTool(wx.ID_SAVE, False)
        self.EnableTool(wx.ID_COPY, False)
        self.EnableTool(wx.ID_CUT, False)
        self.EnableTool(wx.ID_PASTE, False)
        self.EnableTool(wx.ID_UNDO, False)
        self.EnableTool(wx.ID_REDO, False)
        self.Realize()