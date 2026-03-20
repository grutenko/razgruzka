import wx

from src.ui.main_window import MainWindow

app = wx.App(useBestVisual=True)
f = MainWindow()
app.SetTopWindow(f)
f.Show()
app.MainLoop()