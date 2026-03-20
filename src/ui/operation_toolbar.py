import wx

from src.ui.icon import get_icon

ADD_ROW = wx.ID_HIGHEST + 1
REMOVE_ROWS = ADD_ROW + 1
AUTOFILL = ADD_ROW + 2

class OperationToolbar(wx.ToolBar):
    def __init__(self, parent):
        super().__init__(parent, style=wx.TB_FLAT | wx.TB_HORZ_TEXT)
        self.AddTool(ADD_ROW, "Добавить строку", get_icon("add-row"))
        self.AddTool(REMOVE_ROWS, "Удалить строки", get_icon("delete-row"))
        self.AddSeparator()
        self.AddTool(AUTOFILL, "Автоподстановка", get_icon("wand"))
        self.EnableTool(REMOVE_ROWS, False)
        self.Realize()