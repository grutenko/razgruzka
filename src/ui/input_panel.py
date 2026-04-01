import wx
import wx.grid
import wx.lib.newevent
import wx.lib.agw.flatnotebook

from src.ui.widgets.grid import (
    GridEditor,
    Column,
    Model,
    FloatCellType,
    NumberCellType,
    CellType,
    CondFormat,
    CombineCondFormat,
    EVT_GRID_EDITOR_STATE_CHANGED,
)

from src.ui.icon import get_icon

InputChangedEvent, EVT_INPUT_CHANGED = wx.lib.newevent.NewEvent()


def first_line_cond_format_cond(row_index, col_index, old_row, current_row):
    if old_row is None:
        return True
    return old_row[1] != current_row[1] or old_row[2] != current_row[2]


def disable_line_cond_format(row_index, col_index, old_row, current_row):
    return current_row[0] != "1"


class CheckBoxCellType(CellType):
    def __init__(self, Y="1", N=""):
        super().__init__()
        self.Y = Y
        self.N = N

    def get_type_name(self):
        return "checkbox"

    def get_type_descr(self) -> str:
        return "Чекбокс"

    def test_repr(self, value) -> bool:
        return value == "" or value in [self.Y, self.N]

    def from_string(self, value: str):
        return value == self.Y

    def to_string(self, value) -> str:
        return self.Y if value else self.N

    def get_grid_renderer(self) -> wx.grid.GridCellRenderer:
        return wx.grid.GridCellBoolRenderer()

    def get_grid_editor(self) -> wx.grid.GridCellEditor:
        return wx.grid.GridCellBoolEditor()


class InputPanelModel(Model):
    def __init__(self):
        cond_format = CombineCondFormat(
            [
                CondFormat(
                    first_line_cond_format_cond, back_color=wx.Colour(198, 239, 206)
                ),
                CondFormat(
                    disable_line_cond_format,
                    back_color=wx.Colour(243, 243, 243),
                    font_color=wx.Colour(166, 166, 166),
                ),
            ]
        )
        self.columns = {
            "used": Column(
                "used",
                CheckBoxCellType(),
                "Вкл.",
                "Вкл.",
                init_width=35,
                actual_width=35,
                align=wx.ALIGN_CENTER,
                cond_format=cond_format,
            ),
            "BoreHole": Column(
                "BoreHole",
                NumberCellType(),
                "Скв. *",
                "Скв. *",
                init_width=40,
                actual_width=40,
                cond_format=cond_format,
            ),
            "Sample": Column(
                "Sample",
                NumberCellType(),
                "Обр. *",
                "Обр. *",
                init_width=40,
                actual_width=40,
                cond_format=cond_format,
            ),
            "Number": Column(
                "Number",
                NumberCellType(),
                "№ *",
                "№ *",
                init_width=35,
                actual_width=35,
                cond_format=cond_format,
            ),
            "angle": Column(
                "angle",
                FloatCellType(),
                "Угол, град *",
                "Угол, град *",
                cond_format=cond_format,
            ),
            "depth": Column(
                "depth",
                FloatCellType(),
                "Глубина, м *",
                "Глубина, м *",
                cond_format=cond_format,
            ),
            "time": Column(
                "time",
                NumberCellType(),
                "Время *",
                "Время *",
                cond_format=cond_format,
                init_width=70,
                actual_width=70,
            ),
            "E1_before": Column(
                "E1_before",
                FloatCellType(),
                "E1 До *",
                "E1 До *",
                init_width=50,
                actual_width=50,
                cond_format=cond_format,
            ),
            "E2_before": Column(
                "E2_before",
                FloatCellType(),
                "E2 До *",
                "E2 До *",
                init_width=50,
                actual_width=50,
                cond_format=cond_format,
            ),
            "E3_before": Column(
                "E3_before",
                FloatCellType(),
                "E3 До *",
                "E3 До *",
                init_width=50,
                actual_width=50,
                cond_format=cond_format,
            ),
            "E4_before": Column(
                "E4_before",
                FloatCellType(),
                "E4 До *",
                "E4 До *",
                init_width=50,
                actual_width=50,
                cond_format=cond_format,
            ),
            "E1_after": Column(
                "E1_after",
                FloatCellType(),
                "E1 Пос. *",
                "E1 Пос. *",
                init_width=60,
                actual_width=60,
                cond_format=cond_format,
            ),
            "E2_after": Column(
                "E2_after",
                FloatCellType(),
                "E2 Пос. *",
                "E2 Пос. *",
                init_width=60,
                actual_width=60,
                cond_format=cond_format,
            ),
            "E3_after": Column(
                "E3_after",
                FloatCellType(),
                "E3 Пос. *",
                "E3 Пос. *",
                init_width=60,
                actual_width=60,
                cond_format=cond_format,
            ),
            "E4_after": Column(
                "E4_after",
                FloatCellType(),
                "E4 Пос. *",
                "E4 Пос. *",
                init_width=60,
                actual_width=60,
                cond_format=cond_format,
            ),
        }
        self.rows = []
        self.insert_row(0)
        self.insert_row(0)
        self.insert_row(0)
        self.insert_row(0)
        self.insert_row(0)

    def get_columns(self):
        return list(self.columns.values())

    def insert_row(self, row):
        self.rows.insert(row, {"used": "1"})

    def get_row_state(self, row):
        return self.rows[row]

    def delete_row(self, row):
        del self.rows[row]

    def total_rows(self):
        return len(self.rows)

    def get_rows_count(self):
        return self.total_rows()

    def get_value_at(self, col, row):
        column = list(self.columns.values())[col]
        return self.rows[row][column.id] if column.id in self.rows[row] else ""

    def set_value_at(self, col, row, value):
        column = list(self.columns.values())[col]
        self.rows[row][column.id] = value

    def restore_row(self, row_index, state):
        self.rows.insert(row_index, state)


class InputPanelPuassonModel(Model):
    def __init__(self):
        cond_format = CombineCondFormat(
            [
                CondFormat(
                    disable_line_cond_format,
                    back_color=wx.Colour(243, 243, 243),
                    font_color=wx.Colour(166, 166, 166),
                ),
            ]
        )
        self.columns = {
            "used": Column(
                "used",
                CheckBoxCellType(),
                "Вкл.",
                "Вкл.",
                init_width=35,
                actual_width=35,
                align=wx.ALIGN_CENTER,
                cond_format=cond_format,
            ),
            "BoreHole": Column(
                "BoreHole",
                NumberCellType(),
                "Скв.",
                "Скв.",
                init_width=35,
                actual_width=35,
                cond_format=cond_format,
            ),
            "Sample": Column(
                "Sample",
                NumberCellType(),
                "Обр.",
                "Обр.",
                init_width=35,
                actual_width=35,
                cond_format=cond_format,
            ),
            "Number": Column(
                "Number",
                NumberCellType(),
                "№",
                "№",
                init_width=30,
                actual_width=30,
                cond_format=cond_format,
            ),
            "puasson": Column(
                "puasson",
                FloatCellType(),
                "Пуассон",
                "Пуассон",
                init_width=70,
                actual_width=70,
                optional=True,
                cond_format=cond_format,
            ),
        }
        self.rows = []
        self.insert_row(0)
        self.insert_row(0)
        self.insert_row(0)
        self.insert_row(0)
        self.insert_row(0)

    def get_columns(self):
        return list(self.columns.values())

    def insert_row(self, row):
        self.rows.insert(row, {"used": "1"})

    def get_row_state(self, row):
        return self.rows[row]

    def delete_row(self, row):
        del self.rows[row]

    def total_rows(self):
        return len(self.rows)

    def get_rows_count(self):
        return self.total_rows()

    def get_value_at(self, col, row):
        column = list(self.columns.values())[col]
        return self.rows[row][column.id] if column.id in self.rows[row] else ""

    def set_value_at(self, col, row, value):
        column = list(self.columns.values())[col]
        self.rows[row][column.id] = value

    def restore_row(self, row_index, state):
        self.rows.insert(row_index, state)


class InputPanelYungModel(Model):
    def __init__(self):
        cond_format = CombineCondFormat(
            [
                CondFormat(
                    disable_line_cond_format,
                    back_color=wx.Colour(243, 243, 243),
                    font_color=wx.Colour(166, 166, 166),
                ),
            ]
        )
        self.columns = {
            "used": Column(
                "used",
                CheckBoxCellType(),
                "Вкл.",
                "Вкл.",
                init_width=35,
                actual_width=35,
                align=wx.ALIGN_CENTER,
                cond_format=cond_format,
            ),
            "BoreHole": Column(
                "BoreHole",
                NumberCellType(),
                "Скв.",
                "Скв.",
                init_width=35,
                actual_width=35,
                cond_format=cond_format,
            ),
            "Sample": Column(
                "Sample",
                NumberCellType(),
                "Обр.",
                "Обр.",
                init_width=35,
                actual_width=35,
                cond_format=cond_format,
            ),
            "Number": Column(
                "Number",
                NumberCellType(),
                "№",
                "№",
                init_width=30,
                actual_width=30,
                cond_format=cond_format,
            ),
            "yung": Column(
                "yung",
                FloatCellType(),
                "Юнг",
                "Юнг",
                init_width=70,
                actual_width=70,
                optional=True,
                cond_format=cond_format,
            ),
        }
        self.rows = []
        self.insert_row(0)
        self.insert_row(0)
        self.insert_row(0)
        self.insert_row(0)
        self.insert_row(0)

    def get_columns(self):
        return list(self.columns.values())

    def insert_row(self, row):
        self.rows.insert(row, {"used": "1"})

    def get_row_state(self, row):
        return self.rows[row]

    def delete_row(self, row):
        del self.rows[row]

    def total_rows(self):
        return len(self.rows)

    def get_rows_count(self):
        return self.total_rows()

    def get_value_at(self, col, row):
        column = list(self.columns.values())[col]
        return self.rows[row][column.id] if column.id in self.rows[row] else ""

    def set_value_at(self, col, row, value):
        column = list(self.columns.values())[col]
        self.rows[row][column.id] = value

    def restore_row(self, row_index, state):
        self.rows.insert(row_index, state)


class InputPanelBoreHoleModel(Model):
    def __init__(self):
        self.columns = {
            "Number": Column(
                "Number",
                NumberCellType(),
                "№ *",
                "№ *",
                init_width=35,
                actual_width=35,
            ),
        }
        self.rows = []
        self.insert_row(0)
        self.insert_row(0)
        self.insert_row(0)

    def get_columns(self):
        return list(self.columns.values())

    def insert_row(self, row):
        self.rows.insert(row, {"used": "1"})

    def get_row_state(self, row):
        return self.rows[row]

    def delete_row(self, row):
        del self.rows[row]

    def total_rows(self):
        return len(self.rows)

    def get_rows_count(self):
        return self.total_rows()

    def get_value_at(self, col, row):
        column = list(self.columns.values())[col]
        return self.rows[row][column.id] if column.id in self.rows[row] else ""

    def set_value_at(self, col, row, value):
        column = list(self.columns.values())[col]
        self.rows[row][column.id] = value

    def restore_row(self, row_index, state):
        self.rows.insert(row_index, state)


class MeasureModel(Model):
    def __init__(self):
        cond_format = CombineCondFormat(
            [
                CondFormat(
                    disable_line_cond_format,
                    back_color=wx.Colour(243, 243, 243),
                    font_color=wx.Colour(166, 166, 166),
                ),
            ]
        )
        self.columns = {
            "used": Column(
                "used",
                CheckBoxCellType(),
                "Вкл.",
                "Вкл.",
                init_width=35,
                actual_width=35,
                align=wx.ALIGN_CENTER,
                cond_format=cond_format,
            ),
        }
        self.rows = []

    def get_columns(self):
        return list(self.columns.values())

    def insert_row(self, row):
        self.rows.insert(row, {"used": "1"})

    def get_row_state(self, row):
        return self.rows[row]

    def delete_row(self, row):
        del self.rows[row]

    def total_rows(self):
        return len(self.rows)

    def get_rows_count(self):
        return self.total_rows()

    def get_value_at(self, col, row):
        column = list(self.columns.values())[col]
        return self.rows[row][column.id] if column.id in self.rows[row] else ""

    def set_value_at(self, col, row, value):
        column = list(self.columns.values())[col]
        self.rows[row][column.id] = value

    def restore_row(self, row_index, state):
        self.rows.insert(row_index, state)

class BoreHoleMeasurePanel(wx.Panel):
    def __init__(self, parent, title):
        super().__init__(parent)
        sz = wx.BoxSizer(wx.VERTICAL)
        collapse = wx.CollapsiblePane(self, label=title)
        cp = collapse.GetPane()
        csz = wx.BoxSizer(wx.VERTICAL)
        self.sw = wx.SplitterWindow(cp, style=wx.SP_LIVE_UPDATE)
        menu = wx.MenuBar()
        toolbar = wx.ToolBar(self)
        statusbar = wx.StatusBar(self)
        statusbar.SetFieldsCount(4)
        menu.Hide()
        toolbar.Hide()
        statusbar.Hide()
        self.grid = GridEditor(
            self.sw,
            MeasureModel(),
            menu,
            toolbar,
            statusbar,
            header_height=28,
            size=wx.Size(-1, 250),
        )
        collapse.Expand()
        self.nb = wx.Notebook(self.sw)
        self.nb.AddPage(wx.Panel(self.nb), "Главные напряжения")
        self.sw.SplitVertically(self.grid, self.nb, 900)
        self.sw.SetMinimumPaneSize(350)
        self.sw.SetSashGravity(0)
        csz.Add(self.sw, 1, wx.EXPAND)
        sz.Add(collapse, 1, wx.EXPAND)
        cp.SetSizer(csz)
        self.SetSizer(sz)

class MeasurePanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        sz = wx.BoxSizer(wx.VERTICAL)
        self.p = wx.ScrolledWindow(self)
        psz = wx.BoxSizer(wx.VERTICAL)
        mp = BoreHoleMeasurePanel(self.p, title="Вертикальная")
        psz.Add(mp, 0, wx.EXPAND)
        mp = BoreHoleMeasurePanel(self.p, title="Горизонтальная 1")
        psz.Add(mp, 0, wx.EXPAND)
        mp = BoreHoleMeasurePanel(self.p, title="Горизонтальная 2")
        psz.Add(mp, 0, wx.EXPAND)
        self.p.SetSizer(psz)
        sz.Add(self.p, 1, wx.EXPAND)
        self.SetSizer(sz)
        self.p.SetScrollRate(10, 10)
        self.p.FitInside()
        self.Layout()


class InputPanel(wx.Panel):
    def __init__(self, parent, menubar, toolbar, statusbar):
        super().__init__(parent)
        sz = wx.BoxSizer(wx.VERTICAL)
        self.tb = wx.ToolBar(self)
        self.tb.Hide()
        self.nb = wx.lib.agw.flatnotebook.FlatNotebook(
            self,
            agwStyle=wx.lib.agw.flatnotebook.FNB_NO_NAV_BUTTONS
            | wx.lib.agw.flatnotebook.FNB_NO_X_BUTTON,
        )
        self.grid = GridEditor(
            self.nb,
            InputPanelModel(),
            menubar,
            self.tb,
            statusbar,
            header_height=28,
        )
        self.grid.Bind(EVT_GRID_EDITOR_STATE_CHANGED, self.on_state_changed)
        self.image_list = wx.ImageList(12, 12)
        self.nb.AddPage(
            self.grid, "Ввод", True, self.image_list.Add(get_icon("cenarrow"))
        )
        self.measure_panel = MeasurePanel(self.nb)
        self.nb.AddPage(
            self.measure_panel,
            "Измерения",
            True,
            self.image_list.Add(get_icon("cenarrow")),
        )
        self.bore_hole_grid = GridEditor(
            self.nb,
            InputPanelBoreHoleModel(),
            menubar,
            self.tb,
            statusbar,
            header_height=28,
        )
        self.bore_hole_grid.show_errors_view()
        self.nb.AddPage(
            self.bore_hole_grid,
            "Скважины",
            True,
            self.image_list.Add(get_icon("cylinder")),
        )
        self.puasson_grid = GridEditor(
            self.nb,
            InputPanelPuassonModel(),
            menubar,
            self.tb,
            statusbar,
            header_height=28,
        )
        self.puasson_grid.show_errors_view()
        self.nb.AddPage(
            self.puasson_grid, "Пуассон", True, self.image_list.Add(get_icon("nu"))
        )
        self.yung_grid = GridEditor(
            self.nb,
            InputPanelYungModel(),
            menubar,
            self.tb,
            statusbar,
            header_height=28,
        )
        self.yung_grid.show_errors_view()
        self.nb.AddPage(self.yung_grid, "Юнг", True, self.image_list.Add(get_icon("e")))
        self.nb.AssignImageList(self.image_list)
        sz.Add(self.nb, 1, wx.EXPAND)
        self.SetSizer(sz)
        self.grid.apply_controls()
        self.grid.show_errors_view()
        self.nb.SetSelection(0)

    def on_state_changed(self, event):
        wx.PostEvent(self, InputChangedEvent())

    def copy(self):
        self.grid.copy()

    def can_copy(self):
        return self.grid.can_copy()

    def cut(self):
        self.grid.cut()

    def can_cut(self):
        return self.grid.can_cut()

    def paste(self):
        self.grid.paste()

    def can_paste(self):
        return self.grid.can_paste()

    def undo(self):
        self.grid.undo()

    def can_undo(self):
        return self.grid.can_undo()

    def redo(self):
        self.grid.redo()

    def can_redo(self):
        return self.grid.can_redo()

    def can_remove_rows(self):
        return self.grid.can_remove_rows()

    def add_row(self):
        self.grid.add_row()

    def remove_rows(self):
        self.grid.remove_rows()

    def can_find(self):
        return self.grid.can_find()

    def find(self):
        self.grid.find()
