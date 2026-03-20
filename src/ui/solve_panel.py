import wx
import wx.lib.agw.flatnotebook

from src.ui.icon import get_icon
from .threed_panel import ThreeDPanel


class SolvePanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        sz = wx.BoxSizer(wx.VERTICAL)
        self.main_notebook = wx.lib.agw.flatnotebook.FlatNotebook(
            self, agwStyle=wx.lib.agw.flatnotebook.FNB_NO_NAV_BUTTONS
        )
        self.p = wx.Panel(self.main_notebook)
        m_sz = wx.BoxSizer(wx.VERTICAL)
        self.nb = wx.Notebook(self.p, style=wx.NB_RIGHT | wx.BORDER_NONE | wx.NB_NOPAGETHEME)
        self._3dPanel = ThreeDPanel(self.nb)
        self.nb.AddPage(self._3dPanel, "3D")
        m_sz.Add(self.nb, 1, wx.EXPAND)
        self.p.SetSizer(m_sz)
        self._image_list = wx.ImageList(16, 16)
        self.main_notebook.AssignImageList(self._image_list)
        self.main_notebook.AddPage(
            self.p,
            "Рассчет",
            True,
            self._image_list.Add(get_icon("fx@32", scale_to=16)),
        )
        sz.Add(self.main_notebook, 1, wx.EXPAND)
        self.SetSizer(sz)
