import wx

from .input_panel import InputPanel, EVT_INPUT_CHANGED
from .main_menu import MainMenu
from .main_statusbar import MainStatusbar
from .main_toolbar import MainToolbar, ID_DATABASE_WINDOW
from .solve_panel import SolvePanel
from .operation_toolbar import OperationToolbar, ADD_ROW, REMOVE_ROWS
from .database_window import DatabaseWindow


class MainWindow(wx.Frame):
    def __init__(self):
        super().__init__(None, wx.ID_ANY, "Разгрузка", size=wx.Size(1500, 900))
        self.menu = MainMenu()
        self.SetMenuBar(self.menu)
        self.statusbar = MainStatusbar(self)
        self.SetStatusBar(self.statusbar)
        self.toolbar = MainToolbar(self)
        self.toolbar.Realize()
        self.SetToolBar(self.toolbar)
        self.SetMinSize(wx.Size(800, 600))
        sz = wx.BoxSizer(wx.VERTICAL)
        self.op_toolbar = OperationToolbar(self)
        sz.Add(self.op_toolbar, 0, wx.EXPAND)
        self.sw = wx.SplitterWindow(self, style=wx.SP_3DBORDER | wx.SP_LIVE_UPDATE)
        self.input_panel = InputPanel(self.sw, self.menu, self.toolbar, self.statusbar)
        self.solve_panel = SolvePanel(self.sw)
        self.solve_panel.Hide()
        self.sw.SplitVertically(self.input_panel, self.solve_panel, -400)
        self.sw.SetSashGravity(0.5)
        self.sw.SetMinimumPaneSize(300)
        sz.Add(self.sw, 1, wx.EXPAND)
        self.toolbar.Bind(wx.EVT_TOOL, self.on_copy, id=wx.ID_COPY)
        self.toolbar.Bind(wx.EVT_TOOL, self.on_cut, id=wx.ID_CUT)
        self.toolbar.Bind(wx.EVT_TOOL, self.on_paste, id=wx.ID_PASTE)
        self.toolbar.Bind(wx.EVT_TOOL, self.on_undo, id=wx.ID_UNDO)
        self.toolbar.Bind(wx.EVT_TOOL, self.on_redo, id=wx.ID_REDO)
        self.toolbar.Bind(wx.EVT_TOOL, self.on_toggle_fx, id=wx.ID_APPLY)
        self.toolbar.Bind(wx.EVT_TOOL, self.on_open_database_window, id=ID_DATABASE_WINDOW)
        self.op_toolbar.Bind(wx.EVT_TOOL, self.on_add_row, id=ADD_ROW)
        self.op_toolbar.Bind(wx.EVT_TOOL, self.on_remove_rows, id=REMOVE_ROWS)
        self.menu.Bind(wx.EVT_MENU, self.on_copy, id=wx.ID_COPY)
        self.menu.Bind(wx.EVT_MENU, self.on_cut, id=wx.ID_CUT)
        self.menu.Bind(wx.EVT_MENU, self.on_paste, id=wx.ID_PASTE)
        self.menu.Bind(wx.EVT_MENU, self.on_undo, id=wx.ID_UNDO)
        self.menu.Bind(wx.EVT_MENU, self.on_redo, id=wx.ID_REDO)
        self.menu.Bind(wx.EVT_MENU, self.on_find, id=wx.ID_FIND)
        self.database_window = DatabaseWindow(self)

        self.input_panel.Bind(EVT_INPUT_CHANGED, self.on_input_changed)
        self.SetSizer(sz)
        self.Layout()
        self.update_controls_state()

    def on_open_database_window(self, event):
        self.database_window.Show()

    def on_find(self, event):
        self.input_panel.find()

    def on_add_row(self, event):
        self.input_panel.add_row()

    def on_remove_rows(self, event):
        self.input_panel.remove_rows()

    def on_input_changed(self, event):
        self.update_controls_state()

    def on_copy(self, event):
        self.input_panel.copy()

    def on_cut(self, event):
        self.input_panel.cut()

    def on_paste(self, event):
        self.input_panel.paste()

    def on_undo(self, event):
        self.input_panel.undo()

    def on_redo(self, event):
        self.input_panel.redo()

    def on_toggle_fx(self, event):
        if self.sw.GetWindow2() == self.solve_panel:
            self.sw.Unsplit(self.solve_panel)
            self.solve_panel.Hide()
        else:
            self.sw.SplitVertically(self.input_panel, self.solve_panel, -400)
            self.solve_panel.Show()

    def update_controls_state(self):
        self.menu.Enable(wx.ID_COPY, self.input_panel.can_copy())
        self.menu.Enable(wx.ID_CUT, self.input_panel.can_cut())
        self.menu.Enable(wx.ID_PASTE, self.input_panel.can_paste())
        self.menu.Enable(wx.ID_UNDO, self.input_panel.can_undo())
        self.menu.Enable(wx.ID_REDO, self.input_panel.can_redo())
        self.menu.Enable(wx.ID_FIND, self.input_panel.can_find())

        self.toolbar.EnableTool(wx.ID_COPY, self.input_panel.can_copy())
        self.toolbar.EnableTool(wx.ID_CUT, self.input_panel.can_cut())
        self.toolbar.EnableTool(wx.ID_PASTE, self.input_panel.can_paste())
        self.toolbar.EnableTool(wx.ID_UNDO, self.input_panel.can_undo())
        self.toolbar.EnableTool(wx.ID_REDO, self.input_panel.can_redo())
        self.op_toolbar.EnableTool(REMOVE_ROWS, self.input_panel.can_remove_rows())
        self.toolbar.Realize()
