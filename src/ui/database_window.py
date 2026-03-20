import wx

from src.ui.icon import get_icon

import re
from typing import Tuple, List
import pubsub.pub
import wx.lib.agw.flatnotebook
import wx.lib.newevent

from src.database import (
    BoreHole,
    MineObject,
    OrigSampleSet,
    Station,
    DischargeMeasurement,
    DischargeSeries,
    PMSample,
    PMSampleSet,
    CoordSystem,
    is_connected,
    init,
)
from attrdict2 import AttrDict
from src.class_config_provider import ClassConfigProvider
from src.ui.widgets.tree import EVT_WIDGET_TREE_SEL_CHANGED
from src.identity import Identity
from pony.orm import db_session, select, desc, commit, Database
from src.ui.validators import TextValidator, DateValidator
import src.datetimeutil as datetimeutil
from src.delete_object import delete_object
from src.ui.icon import get_art
from src.ui.widgets.tree import (
    EVT_WIDGET_TREE_ACTIVATED,
    EVT_WIDGET_TREE_MENU,
    Tree,
    TreeNode,
)
import src.config as config
import os

__CONFIG_VERSION__ = 2

ObjectSelectedEvent, EVT_OBJECT_SELECTED = wx.lib.newevent.NewEvent()


class StartDialog(wx.Dialog):
    def __init__(self, parent):
        super().__init__(
            parent,
            wx.ID_ANY,
            'База данных "Геомеханика".',
            style=wx.DEFAULT_DIALOG_STYLE,
            size=wx.Size(350, 250),
        )
        self.CenterOnScreen()

        main_sizer = wx.BoxSizer(wx.VERTICAL)

        grid_sizer = wx.BoxSizer(wx.VERTICAL)
        label = wx.StaticText(self, label="Логин*")
        grid_sizer.Add(label, 0, wx.EXPAND)
        self.field_login = wx.TextCtrl(self, size=wx.Size(320, -1))
        self.field_login.SetValidator(
            TextValidator("поле не должно быть пустым", lenMin=1)
        )
        grid_sizer.Add(self.field_login, 0, wx.EXPAND | wx.BOTTOM, border=10)
        label = wx.StaticText(self, label="Пароль*")
        grid_sizer.Add(label, 0, wx.EXPAND)
        self.field_password = wx.TextCtrl(
            self, size=wx.Size(320, -1), style=wx.TE_PASSWORD
        )
        self.field_password.SetValidator(
            TextValidator("поле не должно быть пустым", lenMin=1)
        )
        grid_sizer.Add(self.field_password, 0, wx.EXPAND | wx.BOTTOM, border=10)
        main_sizer.Add(
            grid_sizer, 1, wx.EXPAND | wx.TOP | wx.LEFT | wx.RIGHT, border=10
        )
        collapse = wx.CollapsiblePane(self, label="Параметры подключения")
        collapse_pane = collapse.GetPane()
        collapse_sizer = wx.BoxSizer(wx.VERTICAL)
        label = wx.StaticText(collapse_pane, label="Хост*")
        collapse_sizer.Add(label, 0, wx.LEFT | wx.RIGHT, border=10)
        self.field_host = wx.TextCtrl(collapse_pane)
        self.field_host.SetValidator(
            TextValidator("поле не должно быть пустым", lenMin=1)
        )
        collapse_sizer.Add(
            self.field_host, 0, wx.EXPAND | wx.BOTTOM | wx.LEFT | wx.RIGHT, border=10
        )

        label = wx.StaticText(collapse_pane, label="Порт*")
        collapse_sizer.Add(label, 0, wx.LEFT | wx.RIGHT, border=10)
        self.field_port = wx.SpinCtrl(collapse_pane, max=1000000)
        collapse_sizer.Add(
            self.field_port, 0, wx.EXPAND | wx.BOTTOM | wx.LEFT | wx.RIGHT, border=10
        )

        label = wx.StaticText(collapse_pane, label="База данных*")
        collapse_sizer.Add(label, 0, wx.LEFT | wx.RIGHT, border=10)
        self.field_database = wx.TextCtrl(collapse_pane)
        self.field_database.SetValidator(
            TextValidator("поле не должно быть пустым", lenMin=1)
        )
        collapse_sizer.Add(
            self.field_database,
            0,
            wx.EXPAND | wx.BOTTOM | wx.LEFT | wx.RIGHT,
            border=10,
        )

        collapse_pane.SetSizer(collapse_sizer)
        main_sizer.Add(collapse, 0, wx.EXPAND | wx.BOTTOM, border=10)

        btns = wx.StdDialogButtonSizer()
        self.btn_login = wx.Button(self, label="Войти")
        self.btn_login.SetDefault()
        btns.Add(self.btn_login, 0, wx.EXPAND)
        main_sizer.Add(
            btns, 0, wx.ALIGN_RIGHT | wx.BOTTOM | wx.LEFT | wx.RIGHT, border=10
        )

        self.SetSizer(main_sizer)

        self.Layout()

        self._init()

        self.SetEscapeId(wx.ID_CANCEL)
        self.SetAffirmativeId(wx.ID_OK)

        self.btn_login.Bind(wx.EVT_BUTTON, self._on_login)
        self._old_config_version = False

    def _init(self):
        if "GEOMECH_DEFAULT_HOST" in os.environ:
            host = os.environ["GEOMECH_DEFAULT_HOST"]
        else:
            host = "127.0.0.1"
        if "GEOMECH_DEFAULT_PORT" in os.environ:
            port = str(os.environ["GEOMECH_DEFAULT_PORT"])
        else:
            port = 5432
        if "GEOMECH_DEFAULT_DATABASE" in os.environ:
            database = os.environ["GEOMECH_DEFAULT_DATABASE"]
        else:
            database = "geomech"
        self.field_host.SetValue(host)
        self.field_port.SetValue(port)
        self.field_database.SetValue(database)
        data = config.get("database")
        if data is not None:
            if "login" not in data:
                login = data.user
                self._old_config_version = True
            else:
                login = data.login
            self.field_login.SetValue(login)
            self.field_password.SetValue(data.password)
            self.field_host.SetValue(data.host)
            self.field_port.SetValue(data.port)
            self.field_database.SetValue(data.database)

    def _on_login(self, event):
        if not self.Validate():
            return

        self.btn_login.Disable()

        data = {
            "login": self.field_login.GetValue(),
            "password": self.field_password.GetValue(),
            "database": self.field_database.GetValue(),
            "host": self.field_host.GetValue(),
            "port": self.field_port.GetValue(),
        }
        try:
            db = Database()
            db.bind(
                "postgres",
                user=data["login"],
                password=data["password"],
                host=data["host"],
                database=data["database"],
                port=str(data["port"]),
            )
            db.disconnect()
        except Exception as e:
            wx.MessageBox(
                "Введены неверные доступы к базе данных.\n%s" % repr(e),
                "Ошибка подключения к базе данных.",
                style=wx.ICON_ERROR | wx.OK | wx.OK_DEFAULT,
            )
            print(str(e))
        else:
            config.set("database", AttrDict(data), flush_now=True)
            self.EndModal(wx.ID_OK)
        finally:
            self.btn_login.Enable()


class DialogCreateBoreHole(wx.Dialog):
    @db_session
    def __init__(self, parent, o=None, _type="CREATE"):
        super().__init__(parent, title="Добавить Скважину", size=wx.Size(400, 600))
        self.CenterOnParent()

        self._type = _type
        if _type == "CREATE":
            self.parent = o
        else:
            self.SetTitle("Изменить: %s" % o.Name)
            self._target = o
            self.parent = (
                MineObject[o.mine_object.RID]
                if o.station == None  # noqa: E711
                else Station[o.station.RID]
            )

        top_sizer = wx.BoxSizer(wx.VERTICAL)
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        top_sizer.Add(main_sizer, 1, wx.EXPAND | wx.ALL, border=10)

        if _type == "CREATE":
            autofill_sizer = wx.StaticBoxSizer(
                wx.VERTICAL, self, "Поля для автозаполнения"
            )
            label = wx.StaticText(self, label="Числовой № скважины")
            autofill_sizer.Add(label, 0)
            self.field_orig_no = wx.TextCtrl(self, size=wx.Size(250, -1))
            self.field_orig_no.Bind(wx.EVT_KEY_UP, self._on_orig_no_updated)
            autofill_sizer.Add(self.field_orig_no, 0, wx.EXPAND)
            main_sizer.Add(autofill_sizer, 0, wx.EXPAND)

        label = wx.StaticText(
            self,
            label="Регистрационный номер "
            + ("(автом. из Числового №)*" if _type == "CREATE" else "*"),
        )
        main_sizer.Add(label, 0, wx.EXPAND | wx.TOP, border=10)
        self.field_number = wx.TextCtrl(self, size=wx.Size(250, -1))
        self.field_number.SetValidator(TextValidator(lenMin=1, lenMax=32))
        main_sizer.Add(self.field_number, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(
            self,
            label="Название "
            + ("(автом. из Числового №)*" if _type == "CREATE" else "*"),
        )
        main_sizer.Add(label, 0)
        self.field_name = wx.TextCtrl(self, size=wx.Size(250, -1))
        self.field_name.SetValidator(TextValidator(lenMin=1, lenMax=256))
        main_sizer.Add(self.field_name, 0, wx.EXPAND | wx.BOTTOM, border=10)

        collpane = wx.CollapsiblePane(self, wx.ID_ANY, "Комментарий")
        main_sizer.Add(collpane, 0, wx.GROW)

        comment_pane = collpane.GetPane()
        comment_sizer = wx.BoxSizer(wx.VERTICAL)
        comment_pane.SetSizer(comment_sizer)

        label = wx.StaticText(comment_pane, label="Комментарий")
        comment_sizer.Add(label, 0)
        self.field_comment = wx.TextCtrl(
            comment_pane, size=wx.Size(250, 100), style=wx.TE_MULTILINE
        )
        self.field_comment.SetValidator(TextValidator(lenMin=0, lenMax=512))
        comment_sizer.Add(self.field_comment, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(self, label="Дата закладки скважины / начала измерений*")
        main_sizer.Add(label, 0)
        self.field_start_date = wx.TextCtrl(self)
        self.field_start_date.SetValidator(DateValidator())

        main_sizer.Add(self.field_start_date, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(self, label="Дата завершения измерений")
        main_sizer.Add(label, 0)
        self.field_end_date = wx.TextCtrl(self)
        self.field_end_date.SetValidator(DateValidator(allow_empty=True))
        main_sizer.Add(self.field_end_date, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(self, label="Дата ликвидации скважины")
        main_sizer.Add(label, 0)
        self.field_destroy_date = wx.TextCtrl(self)
        self.field_destroy_date.SetValidator(DateValidator(allow_empty=True))
        main_sizer.Add(self.field_destroy_date, 0, wx.EXPAND | wx.BOTTOM, border=10)

        collpane = wx.CollapsiblePane(self, wx.ID_ANY, "Координаты")
        main_sizer.Add(collpane, 0, wx.GROW)

        coords_pane = collpane.GetPane()
        coords_sizer = wx.BoxSizer(wx.VERTICAL)
        coords_pane.SetSizer(coords_sizer)

        if isinstance(self.parent, Station):
            station = Station[self.parent.RID]
            cs_name = station.mine_object.coord_system.Name
        else:
            cs_name = MineObject[self.parent.RID].coord_system.Name
        label = wx.StaticText(
            coords_pane,
            label="Система координат: "
            + (cs_name if len(cs_name) < 24 else cs_name[:24] + "..."),
        )
        coords_sizer.Add(label, 0, wx.EXPAND | wx.BOTTOM, border=10)

        self.open_cs_transf = wx.Button(
            coords_pane, label="Открыть утилиту перевода координат"
        )
        coords_sizer.Add(self.open_cs_transf, 0, wx.EXPAND)
        self.open_cs_transf.Bind(wx.EVT_BUTTON, self._on_open_cs_transf)

        label = wx.StaticText(coords_pane, label="X (м)")
        coords_sizer.Add(label, 0)
        self.field_x = wx.SpinCtrlDouble(
            coords_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_x.SetDigits(2)
        coords_sizer.Add(self.field_x, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(coords_pane, label="Y (м)")
        coords_sizer.Add(label, 0)
        self.field_y = wx.SpinCtrlDouble(
            coords_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_y.SetDigits(2)
        coords_sizer.Add(self.field_y, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(coords_pane, label="Z (м)")
        coords_sizer.Add(label, 0)
        self.field_z = wx.SpinCtrlDouble(
            coords_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_z.SetDigits(2)
        coords_sizer.Add(self.field_z, 0, wx.EXPAND | wx.BOTTOM, border=10)

        collpane = wx.CollapsiblePane(self, wx.ID_ANY, "Параметры")
        main_sizer.Add(collpane, 0, wx.GROW)

        props_pane = collpane.GetPane()
        props_sizer = wx.BoxSizer(wx.VERTICAL)
        props_pane.SetSizer(props_sizer)

        label = wx.StaticText(props_pane, label="Азимут (град.)")
        props_sizer.Add(label, 0)
        self.field_azimuth = wx.SpinCtrl(props_pane, min=-100000000, max=10000000000)
        props_sizer.Add(self.field_azimuth, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(props_pane, label="Наклон (град.)")
        props_sizer.Add(label, 0)
        self.field_tilt = wx.SpinCtrl(props_pane, min=-100000000, max=10000000000)
        props_sizer.Add(self.field_tilt, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(props_pane, label="Диаметр (мм)")
        props_sizer.Add(label, 0)
        self.field_diameter = wx.SpinCtrl(props_pane, min=-100000000, max=10000000000)
        props_sizer.Add(self.field_diameter, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(props_pane, label="Длина (м)")
        props_sizer.Add(label, 0)
        self.field_length = wx.SpinCtrlDouble(
            props_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_length.SetDigits(2)
        props_sizer.Add(self.field_length, 0, wx.EXPAND | wx.BOTTOM, border=10)

        line = wx.StaticLine(self)
        main_sizer.Add(line, 0, wx.EXPAND | wx.TOP, border=10)

        btn_sizer = wx.StdDialogButtonSizer()
        if _type == "CREATE":
            label = "Создать"
        else:
            label = "Изменить"
        self.btn_save = wx.Button(self, label=label)
        self.btn_save.Bind(wx.EVT_BUTTON, self._on_save)
        self.btn_save.SetDefault()
        btn_sizer.Add(self.btn_save, 0)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.TOP, border=10)

        self.SetSizer(top_sizer)

        self.Layout()
        self.Fit()

        if _type == "UPDATE":
            self._set_fields()

        self.Bind(wx.EVT_CHAR_HOOK, self.OnKeyUP)

    def OnKeyUP(self, event):
        keyCode = event.GetKeyCode()
        if keyCode == wx.WXK_ESCAPE:
            self.EndModal(wx.ID_CANCEL)
        else:
            event.Skip()

    def _set_fields(self):
        o = self._target
        self.field_number.SetValue(o.Number)
        self.field_name.SetValue(o.Name)
        self.field_comment.SetValue(o.Comment if o.Comment is not None else "")
        self.field_x.SetValue(o.X)
        self.field_y.SetValue(o.Y)
        self.field_z.SetValue(o.Z)
        self.field_start_date.SetValue(datetimeutil.decode_date(o.StartDate).__str__())
        if o.EndDate is not None:
            self.field_end_date.SetValue(datetimeutil.decode_date(o.EndDate).__str__())
        if o.DestroyDate is not None:
            self.field_destroy_date.SetValue(
                datetimeutil.decode_date(o.DestroyDate).__str__()
            )
        self.field_azimuth.SetValue(int(o.Azimuth))
        self.field_tilt.SetValue(int(o.Tilt))
        self.field_diameter.SetValue(int(o.Diameter * 1000))
        self.field_length.SetValue(o.Length)

    def _on_open_cs_transf(self, event):
        # dlg = CsTransl(self)
        # dlg.Show()
        # dlg.CenterOnParent()
        ...

    @db_session
    def _on_orig_no_updated(self, event):
        event.Skip()
        if isinstance(self.parent, MineObject):
            parent = MineObject[self.parent.RID]
            name = str(self.field_orig_no.GetValue()) + " на"
            number = str(self.field_orig_no.GetValue())
        else:
            station = Station[self.parent.RID]
            parent = station.mine_object
            name = (
                station.Number.split("@")[0]
                + "/"
                + str(self.field_orig_no.GetValue())
                + " на"
            )
            number = (
                str(self.field_orig_no.GetValue()) + "@" + station.Number.split("@")[0]
            )
        while parent.Level > 0:
            name += " " + parent.Name
            number += "@" + (parent.Name if len(parent.Name) < 4 else parent.Name[:4])
            parent = parent.parent

        self.field_name.SetValue(name)
        self.field_number.SetValue(number)

    @db_session
    def _create_object(self, fields):
        self.o = BoreHole(**fields)

    @db_session
    def _on_save(self, event):
        if not self.Validate():
            return

        fields = {
            "Number": self.field_number.GetValue(),
            "Name": self.field_name.GetValue(),
            "Comment": self.field_comment.GetValue(),
            "X": self.field_x.GetValue(),
            "Y": self.field_y.GetValue(),
            "Z": self.field_z.GetValue(),
            "Azimuth": float(self.field_azimuth.GetValue()),
            "Tilt": float(self.field_tilt.GetValue()),
            "Diameter": float(self.field_diameter.GetValue() / 1000),
            "Length": self.field_length.GetValue(),
        }

        if self._type == "CREATE":
            if isinstance(self.parent, MineObject):
                fields["mine_object"] = MineObject[self.parent.RID]
                fields["station"] = None
            else:
                station = Station[self.parent.RID]
                fields["mine_object"] = station.mine_object
                fields["station"] = station

        fields["StartDate"] = datetimeutil.encode_date(self.field_start_date.GetValue())

        date = self.field_end_date.GetValue()
        if len(date.strip()) > 0:
            fields["EndDate"] = datetimeutil.encode_date(date)

        date = self.field_destroy_date.GetValue()
        if len(date.strip()) > 0:
            fields["DestroyDate"] = datetimeutil.encode_date(date)

        if self._type == "CREATE":
            o = BoreHole(**fields)
        else:
            o = BoreHole[self._target.RID]
            o.set(**fields)

        commit()
        self.o = o
        self.EndModal(wx.ID_OK)


class DialogCreateCore(wx.Dialog):
    @db_session
    def __init__(self, parent, o=None, _type="CREATE"):
        super().__init__(parent, title="Добавить Керн", size=wx.Size(400, 600))
        self.CenterOnParent()

        self._type = _type
        if _type == "CREATE":
            self.parent = o
        else:
            self.SetTitle("Изменить: %s" % o.Name)
            self._target = o
            self.parent = (
                MineObject[o.mine_object.RID]
                if o.bore_hole is None
                else BoreHole[o.bore_hole.RID]
            )

        top_sizer = wx.BoxSizer(wx.VERTICAL)
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        top_sizer.Add(main_sizer, 1, wx.EXPAND | wx.ALL, border=10)

        label = wx.StaticText(self, label="Регистрационный номер*")
        main_sizer.Add(label, 0, wx.EXPAND)
        self.field_number = wx.TextCtrl(self, size=wx.Size(250, -1))
        self.field_number.SetValidator(TextValidator(lenMin=1, lenMax=64))
        main_sizer.Add(self.field_number, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(self, label="Название*")
        main_sizer.Add(label, 0)
        self.field_name = wx.TextCtrl(self, size=wx.Size(250, -1))
        self.field_name.SetValidator(TextValidator(lenMin=1, lenMax=256))
        main_sizer.Add(self.field_name, 0, wx.EXPAND | wx.BOTTOM, border=10)

        collpane = wx.CollapsiblePane(self, wx.ID_ANY, "Комментарий")
        main_sizer.Add(collpane, 0, wx.GROW)

        comment_pane = collpane.GetPane()
        comment_sizer = wx.BoxSizer(wx.VERTICAL)
        comment_pane.SetSizer(comment_sizer)

        label = wx.StaticText(comment_pane, label="Комментарий")
        comment_sizer.Add(label, 0)
        self.field_comment = wx.TextCtrl(
            comment_pane, size=wx.Size(250, 100), style=wx.TE_MULTILINE
        )
        self.field_comment.SetValidator(TextValidator(lenMin=0, lenMax=512))
        comment_sizer.Add(self.field_comment, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(self, label="Дата начала отбора образцов*")
        main_sizer.Add(label, 0)
        self.field_start_date = wx.TextCtrl(self)
        self.field_start_date.SetValidator(DateValidator())
        main_sizer.Add(self.field_start_date, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(self, label="Дата завершения отбора")
        main_sizer.Add(label, 0)
        self.field_end_date = wx.TextCtrl(self)
        self.field_start_date.SetValidator(DateValidator(allow_empty=True))
        main_sizer.Add(self.field_end_date, 0, wx.EXPAND | wx.BOTTOM, border=10)

        line = wx.StaticLine(self)
        main_sizer.Add(line, 0, wx.EXPAND | wx.TOP, border=10)

        btn_sizer = wx.StdDialogButtonSizer()
        if _type == "CREATE":
            label = "Создать"
        else:
            label = "Изменить"
        self.btn_save = wx.Button(self, label=label)
        self.btn_save.SetDefault()
        self.btn_save.Bind(wx.EVT_BUTTON, self._on_save)
        btn_sizer.Add(self.btn_save, 0)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.TOP, border=10)

        self.SetSizer(top_sizer)

        self.Layout()
        self.Fit()

        if _type == "UPDATE":
            self._set_fields()
        else:
            self._apply_fields()

        self.Bind(wx.EVT_CHAR_HOOK, self.OnKeyUP)

    def OnKeyUP(self, event):
        keyCode = event.GetKeyCode()
        if keyCode == wx.WXK_ESCAPE:
            self.EndModal(wx.ID_CANCEL)
        else:
            event.Skip()

    def _set_fields(self):
        o = self._target
        self.field_number.SetValue(o.Number)
        self.field_name.SetValue(o.Name)
        self.field_comment.SetValue(o.Comment if o.Comment is not None else "")
        self.field_start_date.SetValue(
            datetimeutil.decode_date(o.StartSetDate).__str__()
        )
        if o.EndSetDate is not None:
            self.field_end_date.SetValue(
                datetimeutil.decode_date(o.EndSetDate).__str__()
            )

    def _apply_fields(self):
        self.field_name.SetValue("Керн:" + self.parent.Name)
        self.field_number.SetValue("Керн:" + self.parent.Number)
        self.field_start_date.SetValue(
            str(datetimeutil.decode_date(self.parent.StartDate))
        )
        if self.parent.StartDate is not None:
            self.field_end_date.SetValue(
                str(datetimeutil.decode_date(self.parent.EndDate))
            )

    @db_session
    def _on_save(self, event):
        if not self.Validate():
            return

        fields = {
            "Number": self.field_number.GetValue(),
            "Name": self.field_name.GetValue(),
            "Comment": self.field_comment.GetValue(),
            "X": self.parent.X,
            "Y": self.parent.Y,
            "Z": self.parent.Z,
            "SampleType": "CORE",
        }

        if self._type == "CREATE":
            fields["mine_object"] = MineObject[self.parent.mine_object.RID]
            fields["bore_hole"] = BoreHole[self.parent.RID]

        fields["StartSetDate"] = datetimeutil.encode_date(
            self.field_start_date.GetValue()
        )

        date = self.field_end_date.GetValue()
        if len(date.strip()) > 0:
            fields["EndSetDate"] = datetimeutil.encode_date(date)

        if self._type == "CREATE":
            self.o = OrigSampleSet(**fields)
        else:
            self.o = OrigSampleSet[self._target.RID]
            self.o.set(**fields)

        commit()
        self.EndModal(wx.ID_OK)


class CoordSystemCtrl(wx.Choice):
    def __init__(self, parent):
        super().__init__(parent)

        self._coord_systems = []
        self._load_coord_systems()
        if len(self._coord_systems) > 0:
            self.SetSelection(0)

    @db_session
    def _load_coord_systems(self, p=None):
        if p is None:
            coord_systems = select(o for o in CoordSystem if o.Level == 0)
        else:
            coord_systems = select(o for o in CoordSystem if o.parent == p)
        for cs in coord_systems:
            self._coord_systems.append(cs)
            self.Append((" . " * cs.Level) + cs.Name, cs)
            self._load_coord_systems(cs)

    def GetValue(self):
        i = self.GetSelection()
        if i != -1:
            return self._coord_systems[i]
        return None

    def SetValue(self, value):
        for index, o in enumerate(self._coord_systems):
            if o.RID == value.RID:
                self.SetSelection(index)


class DialogCreateMineObject(wx.Dialog):
    @db_session
    def __init__(self, parent, o=None, _type="CREATE"):
        super().__init__(parent, title="Добавить горный объект")
        self.CenterOnParent()
        self._type = _type
        if _type == "CREATE":
            self.parent = o
        else:
            self.SetTitle("Изменить: %s" % o.Name)
            self._target = o
            self.parent = MineObject[o.parent.RID] if o.parent is not None else None

        top_sizer = wx.BoxSizer(wx.VERTICAL)
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        top_sizer.Add(main_sizer, 1, wx.EXPAND | wx.ALL, border=10)

        label = wx.StaticText(self, label="Система координат")
        main_sizer.Add(label, 0)
        self.field_coord_system = CoordSystemCtrl(self)
        main_sizer.Add(self.field_coord_system, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(self, label="Название")
        main_sizer.Add(label, 0)
        self.field_name = wx.TextCtrl(self, size=wx.Size(250, -1))
        self.field_name.SetValidator(TextValidator(lenMin=1, lenMax=256))
        main_sizer.Add(self.field_name, 0, wx.EXPAND | wx.BOTTOM, border=10)

        collpane = wx.CollapsiblePane(self, wx.ID_ANY, "Комментарий")
        main_sizer.Add(collpane, 0, wx.GROW)

        comment_pane = collpane.GetPane()
        comment_sizer = wx.BoxSizer(wx.VERTICAL)
        comment_pane.SetSizer(comment_sizer)

        label = wx.StaticText(comment_pane, label="Комментарий")
        comment_sizer.Add(label, 0)
        self.field_comment = wx.TextCtrl(
            comment_pane, size=wx.Size(250, 100), style=wx.TE_MULTILINE
        )
        self.field_comment.SetValidator(TextValidator(lenMin=0, lenMax=512))
        comment_sizer.Add(self.field_comment, 0, wx.EXPAND | wx.BOTTOM, border=10)

        collpane = wx.CollapsiblePane(self, wx.ID_ANY, "Ограничения координат")
        main_sizer.Add(collpane, 0, wx.GROW)

        colpane_pane = collpane.GetPane()
        colpane_sizer = wx.BoxSizer(wx.VERTICAL)

        self.open_cs_transf = wx.Button(
            colpane_pane, label="Открыть утилиту перевода координат"
        )
        colpane_sizer.Add(self.open_cs_transf, 0, wx.BOTTOM, border=10)
        self.open_cs_transf.Bind(wx.EVT_BUTTON, self._on_open_cs_transf)

        table_sizer = wx.FlexGridSizer(4, 4, 5, 5)
        colpane_sizer.Add(table_sizer, 1, wx.EXPAND)
        colpane_pane.SetSizer(colpane_sizer)

        label = wx.StaticText(colpane_pane, label="")
        table_sizer.Add(label, 0)
        label = wx.StaticText(colpane_pane, label="X (м)")
        table_sizer.Add(label, 0)
        label = wx.StaticText(colpane_pane, label="Y (м)")
        table_sizer.Add(label, 0)
        label = wx.StaticText(colpane_pane, label="Z (м)")
        table_sizer.Add(label, 0)

        label = wx.StaticText(colpane_pane, label="Мин.")
        table_sizer.Add(label, 0)

        self.field_x_min = wx.SpinCtrlDouble(
            colpane_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_x_min.SetDigits(2)
        table_sizer.Add(self.field_x_min, 0)
        self.field_y_min = wx.SpinCtrlDouble(
            colpane_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_y_min.SetDigits(2)
        table_sizer.Add(self.field_y_min, 0)
        self.field_z_min = wx.SpinCtrlDouble(
            colpane_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_z_min.SetDigits(2)
        table_sizer.Add(self.field_z_min, 0)

        label = wx.StaticText(colpane_pane, label="Макс.")
        table_sizer.Add(label, 0)

        self.field_x_max = wx.SpinCtrlDouble(
            colpane_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_x_max.SetDigits(2)
        table_sizer.Add(self.field_x_max, 0)
        self.field_y_max = wx.SpinCtrlDouble(
            colpane_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_y_max.SetDigits(2)
        table_sizer.Add(self.field_y_max, 0)
        self.field_z_max = wx.SpinCtrlDouble(
            colpane_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_z_max.SetDigits(2)
        table_sizer.Add(self.field_z_max, 0)

        line = wx.StaticLine(self)
        main_sizer.Add(line, 0, wx.EXPAND | wx.TOP, border=10)

        btn_sizer = wx.StdDialogButtonSizer()
        if _type == "CREATE":
            label = "Создать"
        else:
            label = "Изменить"
        self.btn_save = wx.Button(self, label=label)
        self.btn_save.Bind(wx.EVT_BUTTON, self._on_save)
        self.btn_save.SetDefault()
        btn_sizer.Add(self.btn_save, 0)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.TOP, border=10)

        self.SetSizer(top_sizer)

        self.Layout()
        self.Fit()

        if _type == "UPDATE":
            self._set_fields()

        self.Bind(wx.EVT_CHAR_HOOK, self.OnKeyUP)

    def OnKeyUP(self, event):
        keyCode = event.GetKeyCode()
        if keyCode == wx.WXK_ESCAPE:
            self.EndModal(wx.ID_CANCEL)
        else:
            event.Skip()

    @db_session
    def _set_fields(self):
        o = self._target
        self.field_name.SetValue(o.Name)
        self.field_comment.SetValue(o.Comment if o.Comment is not None else "")
        self.field_coord_system.SetValue(CoordSystem[o.coord_system.RID])
        self.field_x_min.SetValue(o.X_Min)
        self.field_y_min.SetValue(o.Y_Min)
        self.field_z_min.SetValue(o.Z_Min)
        self.field_x_max.SetValue(o.X_Max)
        self.field_y_max.SetValue(o.Y_Max)
        self.field_z_max.SetValue(o.Z_Max)

    def _on_open_cs_transf(self, event):
        # dlg = CsTransl(self)
        # dlg.Show()
        # dlg.CenterOnParent()
        ...

    @db_session
    def _on_save(self, event):
        if not self.Validate():
            return

        fields = {}

        if self._type == "CREATE":
            if self.parent is not None:
                m = {
                    "REGION": "Регион",
                    "ROCKS": "Горный массив",
                    "FIELD": "Месторождение",
                    "HORIZON": "Горизонт",
                    "EXCAVATION": "Выработка",
                }
                child_mine_object_type = list(m.keys()).__getitem__(
                    list(m.keys()).index(self.parent.Type) + 1
                )
                fields["parent"] = self.parent
                fields["Type"] = child_mine_object_type
                fields["Level"] = self.parent.Level + 1
                fields["HCode"] = (
                    str(self.parent.RID).zfill(8) + "." + str(self.parent.RID).zfill(19)
                )
            else:
                fields["Type"] = "REGION"
                fields["Level"] = 0
                fields["HCode"] = ("0" * 12) + "." + ("0" * 19)
        fields["Name"] = self.field_name.GetValue()
        fields["Comment"] = self.field_comment.GetValue()
        fields["coord_system"] = CoordSystem[self.field_coord_system.GetValue().RID]
        fields["X_Min"] = self.field_x_min.GetValue()
        fields["Y_Min"] = self.field_y_min.GetValue()
        fields["Z_Min"] = self.field_z_min.GetValue()
        fields["X_Max"] = self.field_x_max.GetValue()
        fields["Y_Max"] = self.field_y_max.GetValue()
        fields["Z_Max"] = self.field_z_max.GetValue()

        if self._type == "CREATE":
            fields["coord_system"] = select(
                o for o in CoordSystem if o.RID == fields["coord_system"].RID
            ).first()
            if "parent" in fields:
                fields["parent"] = select(
                    o for o in MineObject if o.RID == fields["parent"].RID
                ).first()
            o = MineObject(**fields)
        else:
            o = MineObject[self._target.RID]
            o.set(**fields)

        commit()
        self.o = o
        self.EndModal(wx.ID_OK)


class DialogCreateStation(wx.Dialog):
    @db_session
    def __init__(self, parent, o=None, _type="CREATE"):
        super().__init__(
            parent, title="Добавить измерительную станцию", size=wx.Size(400, 600)
        )
        self.CenterOnParent()

        self._type = _type
        if _type == "CREATE":
            self.parent = o
        else:
            self.SetTitle("Изменить: %s" % o.Name)
            self._target = o
            self.parent = MineObject[o.mine_object.RID]

        top_sizer = wx.BoxSizer(wx.VERTICAL)
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        top_sizer.Add(main_sizer, 1, wx.EXPAND | wx.ALL, border=10)

        if _type == "CREATE":
            autofill_sizer = wx.StaticBoxSizer(
                wx.VERTICAL, self, "Поля для автозаполнения"
            )
            label = wx.StaticText(self, label="Числовой № станции")
            autofill_sizer.Add(label, 0)
            self.field_orig_no = wx.SpinCtrl(
                self, size=wx.Size(250, -1), min=0, max=100000
            )
            self.field_orig_no.Bind(wx.EVT_KEY_UP, self._on_orig_no_updated)
            autofill_sizer.Add(self.field_orig_no, 0, wx.EXPAND)
            main_sizer.Add(autofill_sizer, 0, wx.EXPAND)

        label = wx.StaticText(
            self,
            label="Регистрационный номер "
            + ("(автом. из Числового №)*" if _type == "CREATE" else "*"),
        )
        main_sizer.Add(label, 0, wx.EXPAND | wx.TOP, border=10)
        self.field_number = wx.TextCtrl(self, size=wx.Size(250, -1))
        self.field_number.SetValidator(TextValidator(lenMin=1, lenMax=32))
        main_sizer.Add(self.field_number, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(
            self,
            label="Название "
            + ("(автом. из Числового №)*" if _type == "CREATE" else "*"),
        )
        main_sizer.Add(label, 0)
        self.field_name = wx.TextCtrl(self, size=wx.Size(250, -1))
        self.field_name.SetValidator(TextValidator(lenMin=1, lenMax=256))
        main_sizer.Add(self.field_name, 0, wx.EXPAND | wx.BOTTOM, border=10)

        collpane = wx.CollapsiblePane(self, wx.ID_ANY, "Комментарий")
        main_sizer.Add(collpane, 0, wx.GROW)

        comment_pane = collpane.GetPane()
        comment_sizer = wx.BoxSizer(wx.VERTICAL)
        comment_pane.SetSizer(comment_sizer)

        label = wx.StaticText(comment_pane, label="Комментарий")
        comment_sizer.Add(label, 0)
        self.field_comment = wx.TextCtrl(
            comment_pane, size=wx.Size(250, 100), style=wx.TE_MULTILINE
        )
        self.field_comment.SetValidator(TextValidator(lenMin=0, lenMax=512))
        comment_sizer.Add(self.field_comment, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(self, label="Дата закладки станции / начала измерений*")
        main_sizer.Add(label, 0)
        self.field_start_date = wx.TextCtrl(self)
        self.field_start_date.SetValidator(DateValidator())
        main_sizer.Add(self.field_start_date, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(self, label="Дата завершения измерений")
        main_sizer.Add(label, 0)
        self.field_end_date = wx.TextCtrl(self)
        self.field_end_date.SetValidator(DateValidator(allow_empty=True))
        main_sizer.Add(self.field_end_date, 0, wx.EXPAND | wx.BOTTOM, border=10)

        collpane = wx.CollapsiblePane(self, wx.ID_ANY, "Координаты")
        main_sizer.Add(collpane, 0, wx.GROW)

        coords_pane = collpane.GetPane()
        coords_sizer = wx.BoxSizer(wx.VERTICAL)
        coords_pane.SetSizer(coords_sizer)

        cs_name = MineObject[self.parent.RID].coord_system.Name
        label = wx.StaticText(
            coords_pane,
            label="Система координат: "
            + (cs_name if len(cs_name) < 24 else cs_name[:24] + "..."),
        )
        coords_sizer.Add(label, 0, wx.EXPAND | wx.BOTTOM, border=10)

        self.open_cs_transf = wx.Button(
            coords_pane, label="Открыть утилиту перевода координат"
        )
        coords_sizer.Add(self.open_cs_transf, 0, wx.EXPAND)
        self.open_cs_transf.Bind(wx.EVT_BUTTON, self._on_open_cs_transf)

        label = wx.StaticText(coords_pane, label="X (м)")
        coords_sizer.Add(label, 0)
        self.field_x = wx.SpinCtrlDouble(
            coords_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_x.SetDigits(2)
        coords_sizer.Add(self.field_x, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(coords_pane, label="Y (м)")
        coords_sizer.Add(label, 0)
        self.field_y = wx.SpinCtrlDouble(
            coords_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_y.SetDigits(2)
        coords_sizer.Add(self.field_y, 0, wx.EXPAND | wx.BOTTOM, border=10)

        label = wx.StaticText(coords_pane, label="Z (м)")
        coords_sizer.Add(label, 0)
        self.field_z = wx.SpinCtrlDouble(
            coords_pane, min=-100000000.0, max=10000000000.0
        )
        self.field_z.SetDigits(2)
        coords_sizer.Add(self.field_z, 0, wx.EXPAND | wx.BOTTOM, border=10)

        line = wx.StaticLine(self)
        main_sizer.Add(line, 0, wx.EXPAND | wx.TOP, border=10)

        btn_sizer = wx.StdDialogButtonSizer()
        if _type == "CREATE":
            label = "Создать"
        else:
            label = "Изменить"
        self.btn_save = wx.Button(self, label=label)
        self.btn_save.Bind(wx.EVT_BUTTON, self._on_save)
        btn_sizer.Add(self.btn_save, 0)
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.TOP, border=10)
        self.btn_save.SetDefault()
        self.SetSizer(top_sizer)

        self.Layout()
        self.Fit()

        if _type == "UPDATE":
            self._set_fields()

        self.Bind(wx.EVT_CHAR_HOOK, self.OnKeyUP)

    def OnKeyUP(self, event):
        keyCode = event.GetKeyCode()
        if keyCode == wx.WXK_ESCAPE:
            self.EndModal(wx.ID_CANCEL)
        else:
            event.Skip()

    def _set_fields(self):
        o = self._target
        self.field_number.SetValue(o.Number)
        self.field_name.SetValue(o.Name)
        self.field_comment.SetValue(o.Comment if o.Comment is not None else "")
        self.field_x.SetValue(o.X)
        self.field_y.SetValue(o.Y)
        self.field_z.SetValue(o.Z)
        self.field_start_date.SetValue(datetimeutil.decode_date(o.StartDate).__str__())
        if o.EndDate is not None:
            self.field_end_date.SetValue(datetimeutil.decode_date(o.EndDate).__str__())

    @db_session
    def _on_orig_no_updated(self, event):
        event.Skip()
        parent = MineObject[self.parent.RID]
        name = str(self.field_orig_no.GetValue()) + " на"
        number = str(self.field_orig_no.GetValue())
        while parent is not None:
            name += " " + parent.Name
            number += "@" + (parent.Name if len(parent.Name) < 4 else parent.Name[:4])
            parent = parent.parent
        self.field_name.SetValue(name)
        self.field_number.SetValue(number)

    def _on_open_cs_transf(self, event):
        # dlg = CsTransl(self)
        # dlg.Show()
        # dlg.CenterOnParent()
        ...

    @db_session
    def _create_object(self, fields):
        fields["mine_object"] = MineObject[fields["mine_object"].RID]
        self.o = Station(**fields)

    @db_session
    def _on_save(self, event):
        if not self.Validate():
            return

        fields = {
            "Name": self.field_name.GetValue(),
            "Number": self.field_number.GetValue(),
            "Comment": self.field_comment.GetValue(),
            "X": self.field_x.GetValue(),
            "Y": self.field_y.GetValue(),
            "Z": self.field_z.GetValue(),
            "HoleCount": 0,
        }

        fields["StartDate"] = datetimeutil.encode_date(self.field_start_date.GetValue())

        if self._type == "CREATE":
            fields["mine_object"] = self.parent

        date = self.field_end_date.GetValue()
        if len(date.strip()) > 0:
            fields["EndDate"] = datetimeutil.encode_date(date)

        if self._type == "CREATE":
            self._create_object(fields)
        else:
            self.o = Station[self._target.RID]
            self.o.set(**fields)
        commit()
        self.EndModal(wx.ID_OK)


class _MineObject_Node(TreeNode):
    @db_session
    def __init__(self, o: MineObject, mine_objects_only=False):
        self.o = MineObject[o.RID]
        self.p = self.o.parent
        self._mine_objects_only = mine_objects_only

    @db_session
    def self_reload(self):
        self.o = MineObject[self.o.RID]

    def get_parent(self) -> TreeNode:
        if self.p is not None:
            return _MineObject_Node(self.p)
        else:
            return _Root_Node()

    def _get_type_name(self):
        m = {
            "REGION": "Регион",
            "ROCKS": "Горный массив",
            "FIELD": "Месторождение",
            "HORIZON": "Горизонт",
            "EXCAVATION": "Выработка",
        }
        return m[self.o.Type]

    def get_name(self) -> str:
        return "[" + self._get_type_name() + "] " + self.o.Name

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    @db_session(optimistic=False)
    def get_subnodes(self) -> List[TreeNode]:
        nodes = []

        def _key(o):
            numbers = re.findall(r"-?\d+\.?\d*", o.Name)
            if len(numbers) > 0:
                try:
                    return float(numbers[-1])
                except ValueError:
                    return numbers[-1]
            return -9999999999

        if not self._mine_objects_only:
            # bore_holes = select(
            #    o
            #    for o in BoreHole
            #    if o.mine_object.RID == self.o.RID and o.station == None  # noqa: E711
            # )
            # bore_holes = sorted(bore_holes, key=_key)
            # for o in bore_holes:
            #    nodes.append(_BoreHole_Node(o))
            stations = list(
                select(o for o in Station if o.mine_object.RID == self.o.RID).order_by(
                    lambda x: desc(x.RID)
                )
            )
            stations = sorted(stations, key=_key)
            for o in stations:
                nodes.append(_Station_Node(o))
        mine_objects = select(o for o in MineObject if o.parent == self.o).order_by(
            lambda x: desc(x.RID)
        )
        mine_objects = sorted(mine_objects, key=_key)
        for o in mine_objects:
            nodes.append(_MineObject_Node(o, mine_objects_only=self._mine_objects_only))
        return nodes

    def __eq__(self, node):
        return isinstance(node, _MineObject_Node) and node.o.RID == self.o.RID


class _Station_Node(TreeNode):
    @db_session
    def __init__(self, o: Station, root_as_parent=False):
        self.o = Station[o.RID]
        self.p = self.o.mine_object
        self._root_as_parent = root_as_parent

    @db_session
    def self_reload(self):
        self.o = Station[self.o.RID]

    def get_parent(self) -> TreeNode:
        if self._root_as_parent:
            return _StationsRoot_Node()
        return _MineObject_Node(self.p)

    def get_name(self) -> str:
        return "[Станция] " + self.o.Name

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "file", get_icon("file", 16)

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "file", get_icon("file", 16)

    # @db_session(optimistic=False)
    # def get_subnodes(self) -> List[TreeNode]:
    #    nodes = []
    #    bore_holes = list(
    #        select(o for o in BoreHole if o.station == self.o).order_by(
    #            lambda x: desc(x.RID)
    #        )
    #    )

    #    def _key(o):
    #        numbers = re.findall(r"-?\d+\.?\d*", o.Name)
    #        if len(numbers) > 0:
    #            try:
    #                return float(numbers[-1])
    #            except ValueError:
    #                return numbers[-1]
    #        return -9999999999

    #    bore_holes = sorted(bore_holes, key=_key)
    #    for o in bore_holes:
    #        nodes.append(_BoreHole_Node(o))
    #    return nodes

    def is_leaf(self):
        return True

    def __eq__(self, o):
        return isinstance(o, _Station_Node) and o.o.RID == self.o.RID


class _BoreHole_Node(TreeNode):
    @db_session
    def __init__(self, o: BoreHole, root_as_parent=False):
        self.o = BoreHole[o.RID]
        self.p_mine_object = self.o.mine_object
        self.p_station = self.o.station
        self._root_as_parent = root_as_parent

    @db_session
    def self_reload(self):
        self.o = BoreHole[self.o.RID]

    def get_parent(self) -> TreeNode:
        if self._root_as_parent:
            return _BoreHolesRoot_Node()
        if self.p_station is not None:
            return _Station_Node(self.p_station)
        else:
            return _MineObject_Node(self.p_mine_object)

    def get_name(self) -> str:
        return "[Скважина] " + self.o.Name

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    @db_session(optimistic=False)
    def get_subnodes(self) -> List[TreeNode]:
        core = select(o for o in OrigSampleSet if o.bore_hole == self.o).first()
        if core is not None:
            return [_Core_Node(core)]
        else:
            return []

    def __eq__(self, o):
        return isinstance(o, _BoreHole_Node) and o.o.RID == self.o.RID


class _Core_Node(TreeNode):
    @db_session
    def __init__(self, o: OrigSampleSet):
        self.o = OrigSampleSet[o.RID]
        self.p = self.o.bore_hole

    @db_session
    def self_reload(self):
        self.o = OrigSampleSet[self.o.RID]

    def get_parent(self) -> TreeNode:
        return _BoreHole_Node(self.p)

    def get_name(self) -> str:
        return "[Керн]"

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "file", get_icon("file")

    def is_leaf(self) -> bool:
        return True

    def __eq__(self, node):
        return isinstance(node, _Core_Node) and node.o.RID == self.o.RID


class _Root_Node(TreeNode):
    def get_name(self) -> str:
        return "Объекты"

    def get_parent(self) -> TreeNode:
        return _Root_Node()

    @db_session(optimistic=False)
    def get_subnodes(self) -> List[TreeNode]:
        nodes = []
        for o in select(o for o in MineObject if o.Level == 0).order_by(
            lambda x: desc(x.RID)
        ):
            nodes.append(_MineObject_Node(o))
        return nodes

    def is_root(self) -> bool:
        return True

    def __eq__(self, o):
        return isinstance(o, _Root_Node)


class _MineObjectsRoot_Node(TreeNode):
    def get_name(self) -> str:
        return "Объекты"

    def get_parent(self) -> TreeNode:
        return _MineObjectsRoot_Node()

    @db_session(optimistic=False)
    def get_subnodes(self) -> List[TreeNode]:
        nodes = []
        for o in select(o for o in MineObject if o.Level == 0).order_by(
            lambda x: desc(x.RID)
        ):
            nodes.append(_MineObject_Node(o, mine_objects_only=True))
        return nodes

    def is_root(self) -> bool:
        return True

    def __eq__(self, o):
        return isinstance(o, _MineObjectsRoot_Node)


class _StationsRoot_Node(TreeNode):
    def get_name(self) -> str:
        return "Объекты"

    def get_parent(self) -> TreeNode:
        return _StationsRoot_Node()

    @db_session(optimistic=False)
    def get_subnodes(self) -> List[TreeNode]:
        nodes = []
        for o in select(o for o in Station).order_by(lambda x: desc(x.RID)):
            nodes.append(_Station_Node(o, root_as_parent=True))
        return nodes

    def is_root(self) -> bool:
        return True

    def __eq__(self, o):
        return isinstance(o, _StationsRoot_Node)


class _BoreHolesRoot_Node(TreeNode):
    def get_name(self) -> str:
        return "Объекты"

    def get_parent(self) -> TreeNode:
        return _BoreHolesRoot_Node()

    def is_root(self) -> bool:
        return True

    @db_session(optimistic=False)
    def get_subnodes(self) -> List[TreeNode]:
        nodes = []
        for o in select(o for o in BoreHole).order_by(lambda x: desc(x.RID)):
            nodes.append(_BoreHole_Node(o, root_as_parent=True))
        return nodes

    def __eq__(self, o):
        return isinstance(o, _BoreHolesRoot_Node)


OpenSelfEditorEvent, EVT_TREE_OPEN_SELF_EDITOR = wx.lib.newevent.NewEvent()


class _Q_Result_Node(TreeNode):
    def __init__(self, o, parent):
        self.o = o
        self.parent = parent

    def get_name(self):
        return self.o.get_tree_name()

    def get_parent(self):
        return self.parent

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "file", get_icon("file", 16)

    def __eq__(self, node):
        return (
            isinstance(node, _Q_Result_Node)
            and isinstance(node.o, self.o.__class__)
            and node.o.RID == self.o.RID
        )

    def is_leaf(self):
        return True


class _Q_Region_Node(TreeNode):
    def __init__(self, q, parent):
        self.o = None
        self.q = q
        self.parent = parent

    @db_session
    def get_name(self) -> str:
        return "Регионы (%s)" % self.query().count()

    def get_parent(self):
        return self.parent

    @db_session
    def query(self):
        return select(o for o in MineObject if o.Type == "REGION" and self.q in o.Name)

    @db_session
    def get_subnodes(self):
        nodes = []
        for o in self.query():
            nodes.append(_Q_Result_Node(o, self))
        return nodes

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    def __eq__(self, node):
        return isinstance(node, _Q_Region_Node)


class _Q_Rocks_Node(TreeNode):
    def __init__(self, q, parent):
        self.o = None
        self.q = q
        self.parent = parent

    @db_session
    def query(self):
        return select(o for o in MineObject if o.Type == "ROCKS" and self.q in o.Name)

    @db_session
    def get_name(self) -> str:
        return "Горные массивы (%s)" % self.query().count()

    def get_parent(self):
        return self.parent

    @db_session
    def get_subnodes(self):
        nodes = []
        for o in select(
            o for o in MineObject if o.Type == "ROCKS" and self.q in o.Name
        ):
            nodes.append(_Q_Result_Node(o, self))
        return nodes

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    def __eq__(self, node):
        return isinstance(node, _Q_Rocks_Node)


class _Q_Fields_Node(TreeNode):
    def __init__(self, q, parent):
        self.o = None
        self.q = q
        self.parent = parent

    @db_session
    def query(self):
        return select(o for o in MineObject if o.Type == "FIELD" and self.q in o.Name)

    @db_session
    def get_name(self) -> str:
        return "Месторождения (%s)" % self.query().count()

    def get_parent(self):
        return self.parent

    @db_session
    def get_subnodes(self):
        nodes = []
        for o in select(
            o for o in MineObject if o.Type == "FIELD" and self.q in o.Name
        ):
            nodes.append(_Q_Result_Node(o, self))
        return nodes

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    def __eq__(self, node):
        return isinstance(node, _Q_Fields_Node)


class _Q_Horizons_Node(TreeNode):
    def __init__(self, q, parent):
        self.o = None
        self.q = q
        self.parent = parent

    @db_session
    def get_name(self) -> str:
        return "Горизонты (%s)" % self.query().count()

    @db_session
    def query(self):
        return select(o for o in MineObject if o.Type == "HORIZON" and self.q in o.Name)

    def get_parent(self):
        return self.parent

    @db_session
    def get_subnodes(self):
        nodes = []
        for o in select(
            o for o in MineObject if o.Type == "HORIZON" and self.q in o.Name
        ):
            nodes.append(_Q_Result_Node(o, self))
        return nodes

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    def __eq__(self, node):
        return isinstance(node, _Q_Horizons_Node)


class _Q_Excavations_Node(TreeNode):
    def __init__(self, q, parent):
        self.o = None
        self.q = q
        self.parent = parent

    @db_session
    def get_name(self) -> str:
        return "Выработки (%s)" % self.query().count()

    @db_session
    def query(self):
        return select(
            o for o in MineObject if o.Type == "EXCAVATIO" and self.q in o.Name
        )

    def get_parent(self):
        return self.parent

    @db_session
    def get_subnodes(self):
        nodes = []
        for o in select(
            o for o in MineObject if o.Type == "EXCAVATION" and self.q in o.Name
        ):
            nodes.append(_Q_Result_Node(o, self))
        return nodes

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    def __eq__(self, node):
        return isinstance(node, _Q_Excavations_Node)


class _Q_Stations_Node(TreeNode):
    def __init__(self, q, parent):
        self.o = None
        self.q = q
        self.parent = parent

    @db_session
    def get_name(self) -> str:
        return "Станции (%s)" % self.query().count()

    @db_session
    def query(self):
        return select(o for o in Station if self.q in o.Name)

    @db_session
    def get_subnodes(self):
        nodes = []

        def _key(o):
            numbers = re.findall(r"-?\d+\.?\d*", o.Name)
            if len(numbers) > 0:
                try:
                    return float(numbers[-1])
                except ValueError:
                    return numbers[-1]
            return -9999999999

        items = list(self.query())
        items = sorted(items, key=_key)
        for o in items:
            nodes.append(_Q_Result_Node(o, self))
        return nodes

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    def __eq__(self, node):
        return isinstance(node, _Q_Stations_Node)


class _Q_BoreHoles_Node(TreeNode):
    def __init__(self, q, parent):
        self.o = None
        self.q = q
        self.parent = parent

    @db_session
    def get_name(self) -> str:
        return "Скважины (%s)" % self.query().count()

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    @db_session
    def query(self):
        return select(o for o in BoreHole if self.q in o.Name)

    @db_session
    def get_subnodes(self):
        nodes = []

        def _key(o):
            numbers = re.findall(r"-?\d+\.?\d*", o.Name)
            if len(numbers) > 0:
                try:
                    return float(numbers[-1])
                except ValueError:
                    return numbers[-1]
            return -9999999999

        items = list(self.query())
        items = sorted(items, key=_key)
        for o in items:
            nodes.append(_Q_Result_Node(o, self))
        return nodes

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    def __eq__(self, node):
        return isinstance(node, _Q_BoreHoles_Node)


class _Q_Stuf_Node(TreeNode):
    def __init__(self, q, parent):
        self.o = None
        self.q = q
        self.parent = parent

    @db_session
    def get_name(self) -> str:
        return "Штуфы (%s)" % self.query().count()

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    @db_session
    def query(self):
        return select(
            o for o in OrigSampleSet if self.q in o.Name and o.SampleType == "STUFF"
        )

    @db_session
    def get_subnodes(self):
        nodes = []
        for o in self.query():
            nodes.append(_Q_Result_Node(o, self))
        return nodes

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    def __eq__(self, node):
        return isinstance(node, _Q_Stuf_Node)


class _Q_Disperse_Node(TreeNode):
    def __init__(self, q, parent):
        self.o = None
        self.q = q
        self.parent = parent

    @db_session
    def get_name(self) -> str:
        return "Дисперсные материалы (%s)" % self.query().count()

    def get_icon(self) -> Tuple[str, wx.Bitmap] | None:
        return "folder", get_icon("folder", 16)

    @db_session
    def query(self):
        return select(
            o for o in OrigSampleSet if self.q in o.Name and o.SampleType == "DISPERSE"
        )

    @db_session
    def get_subnodes(self):
        nodes = []
        for o in self.query():
            nodes.append(_Q_Result_Node(o, self))
        return nodes

    def get_icon_open(self) -> Tuple[str | wx.Bitmap] | None:
        return "folder-open", get_icon("folder-open", 16)

    def __eq__(self, node):
        return isinstance(node, _Q_Disperse_Node)


class _Q_Root_Node(TreeNode):
    def __init__(self, q, mode="all"):
        self.o = None
        self.q = q
        self.mode = mode

    def get_name(self) -> str:
        return "Объекты"

    def get_parent(self) -> TreeNode:
        return _Root_Node()

    @db_session(optimistic=False)
    def get_subnodes(self) -> List[TreeNode]:
        nodes = []
        if self.mode == "all" or self.mode == "region":
            nodes.append(_Q_Region_Node(self.q, self))
        if self.mode == "all" or self.mode == "rocks":
            nodes.append(_Q_Rocks_Node(self.q, self))
        if self.mode == "all" or self.mode == "fields":
            nodes.append(_Q_Fields_Node(self.q, self))
        if self.mode == "all" or self.mode == "horizons":
            nodes.append(_Q_Horizons_Node(self.q, self))
        if self.mode == "all" or self.mode == "excavations":
            nodes.append(_Q_Excavations_Node(self.q, self))
        if self.mode == "all" or self.mode == "stations":
            nodes.append(_Q_Stations_Node(self.q, self))
        if self.mode == "all" or self.mode == "bore_holes":
            nodes.append(_Q_BoreHoles_Node(self.q, self))
        if self.mode == "all" or self.mode == "stuff":
            nodes.append(_Q_Stuf_Node(self.q, self))
        if self.mode == "all" or self.mode == "disperse":
            nodes.append(_Q_Disperse_Node(self.q, self))
        return nodes

    def is_root(self) -> bool:
        return True

    def __eq__(self, o):
        return isinstance(o, _Q_Root_Node)


class TreeWidget(Tree):
    def __init__(self, parent):
        super().__init__(parent)
        self.bind_all()
        self.set_root_node(_Root_Node())
        self._mode = "all"
        self.find_mode = False
        self.Bind(EVT_WIDGET_TREE_MENU, self._on_node_context_menu)
        self.Bind(EVT_WIDGET_TREE_ACTIVATED, self._on_node_activated)

    def _create_node(self, o):
        node = None
        if isinstance(o, MineObject):
            node = _MineObject_Node(o)
        elif isinstance(o, Station):
            node = _Station_Node(o)
        elif isinstance(o, BoreHole):
            node = _BoreHole_Node(o)
        elif isinstance(o, OrigSampleSet) and self.find_mode:
            node = _Core_Node(o)
        elif isinstance(o, MineObject) and self.find_mode and o.Type == "REGION":
            node = _Q_Result_Node(o, _Q_Region_Node(self.q, self.get_current_root()))
        elif isinstance(o, MineObject) and self.find_mode and o.Type == "ROCKS":
            node = _Q_Result_Node(o, _Q_Rocks_Node(self.q, self.get_current_root()))
        elif isinstance(o, MineObject) and self.find_mode and o.Type == "FIELD":
            node = _Q_Result_Node(o, _Q_Fields_Node(self.q, self.get_current_root()))
        elif isinstance(o, MineObject) and self.find_mode and o.Type == "HORIZON":
            node = _Q_Result_Node(o, _Q_Horizons_Node(self.q, self.get_current_root()))
        elif isinstance(o, MineObject) and self.find_mode and o.Type == "EXCAVATION":
            node = _Q_Result_Node(
                o, _Q_Excavations_Node(self.q, self.get_current_root())
            )
        elif isinstance(o, Station) and self.find_mode:
            node = _Q_Result_Node(o, _Q_Stations_Node(self.q, self.get_current_root()))
        elif isinstance(o, BoreHole) and self.find_mode:
            node = _Q_Result_Node(o, _Q_BoreHoles_Node(self.q, self.get_current_root()))
        elif (
            isinstance(o, OrigSampleSet) and o.SampleType == "STUFF" and self.find_mode
        ):
            node = _Q_Result_Node(o, _Q_Stuf_Node(self.q, self.get_current_root()))
        elif (
            isinstance(o, OrigSampleSet)
            and o.SampleType == "DISPERSE"
            and self.find_mode
        ):
            node = _Q_Result_Node(o, _Q_Disperse_Node(self.q, self.get_current_root()))

        return node

    def make_node(self, o):
        return self._create_node(o)

    @db_session
    def _on_node_activated(self, event):
        if (
            isinstance(event.node.o, OrigSampleSet)
            and select(
                o for o in DischargeSeries if o.orig_sample_set == event.node.o
            ).count()
            > 0
        ):
            pubsub.pub.sendMessage(
                "cmd.dm.open",
                target=self,
                identity=Identity(event.node.o, event.node.o),
            )

    @db_session
    def _mine_object_context_menu(self, node: _MineObject_Node, point: wx.Point):
        self._current_object = node.o
        menu = wx.Menu()
        subnode_menu = wx.Menu()
        m = {
            "REGION": "Регион",
            "ROCKS": "Горный массив",
            "FIELD": "Месторождение",
            "HORIZON": "Горизонт",
            "EXCAVATION": "Выработка",
        }

        if node.o.Type != "EXCAVATION":
            child_mine_object_name = list(m.values()).__getitem__(
                list(m.keys()).index(node.o.Type) + 1
            )
            item = subnode_menu.Append(wx.ID_ANY, child_mine_object_name)
            subnode_menu.Bind(wx.EVT_MENU, self._on_create_mine_object, item)
            subnode_menu.AppendSeparator()

        item = subnode_menu.Append(wx.ID_ANY, "Измерительную станцию")
        subnode_menu.Bind(wx.EVT_MENU, self._on_create_station, item)
        item = subnode_menu.Append(wx.ID_ANY, "Скважину")
        item.SetBitmap(get_icon("wand"))
        subnode_menu.Bind(wx.EVT_MENU, self._on_create_bore_hole, item)
        item = menu.AppendSubMenu(subnode_menu, "Добавить")
        item.SetBitmap(get_art(wx.ART_NEW, scale_to=16))
        item = menu.Append(wx.ID_ANY, "Изменить")
        item.SetBitmap(get_icon("edit", scale_to=16))
        menu.Bind(wx.EVT_MENU, self._on_open_self_editor, item)
        menu.AppendSeparator()
        item = menu.Append(wx.ID_ANY, "Удалить")
        item.SetBitmap(get_icon("delete", scale_to=16))
        menu.Bind(wx.EVT_MENU, self._on_delete_mine_object, item)
        menu.AppendSeparator()
        if node.o.Type == "FIELD":
            m = wx.Menu()
            sample_sets = select(o for o in PMSampleSet if o.mine_object == node.o)
            for o in sample_sets:
                count = select(
                    sample for sample in PMSample if sample.pm_sample_set == o
                ).count()
                item = m.Append(
                    wx.ID_ANY,
                    "Дог. %s Проба №%s (образцов: %d)"
                    % (o.pm_test_series.Name, o.Number, count),
                )
                self._on_open_pm_sample_set_bind(m, o)
            menu.AppendSubMenu(m, "ФМС")
        item = menu.Append(wx.ID_ANY, "Сопутствующие материалы")
        item.SetBitmap(get_icon("versions"))
        menu.Bind(wx.EVT_MENU, self._on_open_supplied_data, item)
        self.PopupMenu(menu, point)

    def _on_open_pm_sample_set_bind(self, menu, pm_sample_set):
        def handler(event):
            pubsub.pub.sendMessage(
                "cmd.pm.open", target=self, pm_sample_set=pm_sample_set
            )

        menu.Bind(wx.EVT_MENU, handler)

    def change_mode(self, mode):
        if mode == "all":
            node = _Root_Node()
        elif mode == "mine_objects":
            node = _MineObjectsRoot_Node()
        elif mode == "stations":
            node = _StationsRoot_Node()
        elif mode == "bore_holes":
            node = _BoreHolesRoot_Node()
        else:
            return
        sel = self.get_current_node()
        self.set_root_node(node)
        if self is not None:
            self.select_node(sel)
        self._mode = mode

    def _create_object(self, parent_object, instance_class):
        window = wx.GetApp().GetTopWindow().FindFocus().GetTopLevelParent()
        if instance_class == MineObject:
            dlg = DialogCreateMineObject(window, parent_object)
        elif instance_class == Station:
            dlg = DialogCreateStation(window, self._current_object)
        elif instance_class == BoreHole:
            dlg = DialogCreateBoreHole(window, self._current_object)
        elif instance_class == OrigSampleSet:
            dlg = DialogCreateCore(window, self._current_object)
        if dlg.ShowModal() == wx.ID_OK:
            # Элемент дерева - объект родителя перезагружается из базы данных
            self.soft_reload_childrens(self._current_node)
            self.select_node(self._create_node(dlg.o))
            pubsub.pub.sendMessage("object.added", o=dlg.o)

    def _on_create_mine_object(self, event):
        self._create_object(self._current_object, MineObject)

    def _on_create_station(self, event):
        self._create_object(self._current_object, Station)

    def _on_create_bore_hole(self, event):
        self._create_object(self._current_object, BoreHole)

    def _delete_object(self, node):
        if isinstance(node.o, MineObject):
            relations = [
                "childrens",
                "stations",
                "bore_holes",
                "orig_sample_sets",
                "discharge_series",
                "rock_bursts",
            ]
        elif isinstance(node.o, Station):
            relations = ["bore_holes"]
        elif isinstance(node.o, BoreHole):
            relations = ["orig_sample_sets"]
        elif isinstance(node.o, OrigSampleSet):
            relations = ["discharge_series", "discharge_measurements", "pm_samples"]

        if delete_object(node.o, relations):
            pubsub.pub.sendMessage("object.deleted", o=node.o)
            self.soft_reload_childrens(node.get_parent())

    def _on_delete_mine_object(self, event):
        self._delete_object(self._current_node)

    def _station_context_menu(self, node: _Station_Node, point: wx.Point):
        menu = wx.Menu()
        subnode_menu = wx.Menu()
        item = subnode_menu.Append(wx.ID_ANY, "Скважину")
        item.SetBitmap(get_icon("wand"))
        subnode_menu.Bind(wx.EVT_MENU, self._on_create_bore_hole, item)
        item = menu.AppendSubMenu(subnode_menu, "Добавить")
        item.SetBitmap(get_art(wx.ART_NEW, scale_to=16))
        item = menu.Append(wx.ID_ANY, "Изменить")
        item.SetBitmap(get_icon("edit", scale_to=16))
        menu.Bind(wx.EVT_MENU, self._on_open_self_editor, item)
        menu.AppendSeparator()
        item = menu.Append(wx.ID_ANY, "Удалить")
        item.SetBitmap(get_icon("delete", scale_to=16))
        menu.Bind(wx.EVT_MENU, self._on_delete_station, item)
        menu.AppendSeparator()
        item = menu.Append(wx.ID_ANY, "Сопутствующие материалы")
        item.SetBitmap(get_icon("versions"))
        menu.Bind(wx.EVT_MENU, self._on_open_supplied_data, item)
        self.PopupMenu(menu, point)

    def _on_delete_station(self, event):
        self._delete_object(self._current_node)

    @db_session
    def _bore_hole_context_menu(self, node: _BoreHole_Node, point: wx.Point):
        self._current_object = node.o
        menu = wx.Menu()
        subnode_menu = wx.Menu()
        core = select(o for o in OrigSampleSet if o.bore_hole == node.o).first()
        if core is not None:
            item = subnode_menu.Append(wx.ID_ANY, "(Добавлен) Привязать Керн")
            item.Enable(False)
        else:
            item = subnode_menu.Append(wx.ID_ANY, "Привязать Керн")
            subnode_menu.Bind(wx.EVT_MENU, self._on_create_core, item)
        item = menu.AppendSubMenu(subnode_menu, "Добавить")
        item.SetBitmap(get_art(wx.ART_NEW, scale_to=16))
        item = menu.Append(wx.ID_ANY, "Изменить")
        item.SetBitmap(get_icon("edit", scale_to=16))
        menu.Bind(wx.EVT_MENU, self._on_open_self_editor, item)
        menu.AppendSeparator()
        item = menu.Append(wx.ID_ANY, "Удалить")
        item.SetBitmap(get_icon("delete", scale_to=16))

        menu.Bind(wx.EVT_MENU, self._on_delete_bore_hole, item)
        menu.AppendSeparator()

        item = menu.Append(wx.ID_ANY, "Сопутствующие материалы")
        item.SetBitmap(get_icon("versions"))
        menu.Bind(wx.EVT_MENU, self._on_open_supplied_data, item)
        self.PopupMenu(menu, point)

    def _on_create_core(self, event):
        self._create_object(self._current_object, OrigSampleSet)

    def _on_delete_bore_hole(self, event):
        self._delete_object(self._current_node)

    @db_session
    def _core_context_menu(self, node: _Core_Node, point: wx.Point):
        self._current_object = node.o
        menu = wx.Menu()
        item = menu.Append(wx.ID_ANY, "Изменить")
        item.SetBitmap(get_icon("edit", scale_to=16))
        menu.Bind(wx.EVT_MENU, self._on_open_self_editor, item)
        item = menu.Append(wx.ID_ANY, "Удалить")
        item.SetBitmap(get_icon("delete", scale_to=16))
        menu.Bind(wx.EVT_MENU, self._on_delete_core, item)
        menu.AppendSeparator()
        m = wx.Menu()
        series = select(
            o for o in DischargeSeries if o.orig_sample_set == node.o
        ).first()
        if series is None:
            item = m.Append(wx.ID_ANY, "(Серия не создана) Открыть")
            item.Enable(False)
        else:
            count = select(
                o for o in DischargeMeasurement if o.orig_sample_set == node.o
            ).count()
            item = m.Append(wx.ID_ANY, "Открыть (замеров: %d)" % count)
        item.SetBitmap(get_icon("book-stack"))
        m.Bind(wx.EVT_MENU, self._on_select_dm, item)
        if series is None:
            item = m.Append(wx.ID_ANY, "(Серия не создана) Удалить серию замеров")
            item.Enable(False)
        else:
            item = m.Append(wx.ID_ANY, "Удалить серию замеров")
            m.Bind(wx.EVT_MENU, self._on_delete_discharge_series, item)
        if series is not None:
            item = m.Append(wx.ID_ANY, "(Привязано) Создать серию замеров")
            item.Enable(False)
        else:
            item = m.Append(wx.ID_ANY, "Создать серию замеров")
            m.Bind(wx.EVT_MENU, self._on_create_discharge_series, item)
        menu.AppendSubMenu(m, "Разгрузочные замеры")
        item = menu.Append(wx.ID_ANY, "Сопутствующие материалы")
        item.SetBitmap(get_icon("versions"))
        menu.Bind(wx.EVT_MENU, self._on_open_supplied_data, item)
        self.PopupMenu(menu, point)

    def _on_delete_discharge_series(self, event):
        o = self._current_object
        # Посылаем команду открытия окна создания серии замеров
        pubsub.pub.sendMessage("cmd.dm.delete", target=self, core=o)

    def _on_create_discharge_series(self, event):
        o = self._current_object
        # Посылаем команду открытия окна создания серии замеров
        pubsub.pub.sendMessage("cmd.dm.create", target=self, core=o)
        pubsub.pub.sendMessage(
            "cmd.dm.open", target=self, identity=Identity(o, o, None)
        )

    def _on_select_dm(self, event):
        o = self._current_object
        # Посылаем запрос на открытие вкладки таблицы замеров для этого керна
        pubsub.pub.sendMessage(
            "cmd.dm.open", target=self, identity=Identity(o, o, None)
        )

    def _on_open_supplied_data(self, event):
        pubsub.pub.sendMessage("cmd.supplied_data.show", target=self)

    def _on_delete_core(self, event):
        self._delete_object(self._current_node)

    def _open_context_menu(self, node: TreeNode, point: wx.Point):
        self._current_object = node.o
        self._current_node = node
        if isinstance(node, _MineObject_Node):
            self._mine_object_context_menu(node, point)
        elif isinstance(node, _Station_Node):
            self._station_context_menu(node, point)
        elif isinstance(node, _BoreHole_Node):
            self._bore_hole_context_menu(node, point)
        elif isinstance(node, _Core_Node):
            self._core_context_menu(node, point)
        elif isinstance(node, _Q_Result_Node):
            self.result_context_menu(node, point)

    def result_context_menu(self, node, point):
        self._current_object = node.o
        menu = wx.Menu()
        menu.Append(wx.ID_OPEN, "Показать в дереве")
        menu.Bind(wx.EVT_MENU, self.on_show_in_tree, id=wx.ID_OPEN)
        self.PopupMenu(menu, point)

    def on_show_in_tree(self, event):
        self.end_find()
        node = self.make_node(self._current_object)
        if node is not None:
            self.select_node(node)

    def _on_node_context_menu(self, event):
        self._open_context_menu(event.node, event.point)

    def reload_object(self, o):
        if isinstance(o, MineObject):
            node = _MineObject_Node(o)
        elif isinstance(o, Station):
            node = _Station_Node(o)
        elif isinstance(o, BoreHole):
            node = _BoreHole_Node(o)
        elif isinstance(o, OrigSampleSet) and o.SampleType == "CORE":
            node = _Core_Node(o)
        else:
            return
        self.soft_reload_node(node)

    def _on_open_self_editor(self, event):
        wx.PostEvent(self, OpenSelfEditorEvent(target=self._current_object))

    def select_by_identity(self, identity):
        if isinstance(identity.rel_data_o, MineObject) and self._mode in [
            "all",
            "mine_objects",
        ]:
            node = _MineObject_Node(
                identity.rel_data_o, mine_objects_only=self._mode == "mine_objects"
            )
        elif isinstance(identity.rel_data_o, Station) and self._mode in [
            "all",
            "stations",
        ]:
            node = _Station_Node(
                identity.rel_data_o, root_as_parent=self._mode == "stations"
            )
        elif isinstance(identity.rel_data_o, BoreHole) and self._mode in [
            "all",
            "stations",
            "bore_holes",
        ]:
            node = _BoreHole_Node(
                identity.rel_data_o, root_as_parent=self._mode == "bore_holes"
            )
        elif isinstance(identity.rel_data_o, OrigSampleSet) and self._mode in [
            "all",
            "stations",
            "bore_holes",
        ]:
            node = _Core_Node(identity.rel_data_o)
        else:
            return

        self.select_node(node)

    def start_find(self, q, mode):
        self.find_mode = True
        self.set_root_node(_Q_Root_Node(q, mode))

    def end_find(self):
        self.find_mode = False
        self.set_root_node(_Root_Node())

    def is_in_find_mode(self):
        return isinstance(self.get_current_node(), _Q_Root_Node)


class Objects(wx.Panel):
    def __init__(self, parent, menubar, toolbar, statusbar):
        super().__init__(parent)
        self.mode = "all"
        self._config_provider = ClassConfigProvider(
            __name__ + "." + self.__class__.__name__, __CONFIG_VERSION__
        )
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        self._tree_search = wx.SearchCtrl(self)
        menu = wx.Menu()
        item = menu.AppendRadioItem(1, "Искать все")
        item.Check(True)
        item = menu.AppendRadioItem(2, "Только Регионы")
        item = menu.AppendRadioItem(3, "Только Горные массивы")
        item = menu.AppendRadioItem(4, "Только Месторождения")
        item = menu.AppendRadioItem(5, "Только Станции")
        item = menu.AppendRadioItem(6, "Только Скважины")
        self._tree_search.SetMenu(menu)
        self._tree_search.SetDescriptiveText("Введите часть названия")
        self._tree_search.Bind(wx.EVT_SEARCH, self.on_search)
        main_sizer.Add(self._tree_search, 0, wx.EXPAND)

        self.tree = TreeWidget(self)
        main_sizer.Add(self.tree, 1, wx.EXPAND)

        self._view_choice = wx.Choice(
            self,
            choices=[
                "Показывать все",
                "Только Горные объекты",
                "Только Станции",
                "Только Скважины",
            ],
        )
        self._view_choice.Bind(wx.EVT_CHOICE, self._on_change_mode)
        self._view_choice.SetSelection(0)
        main_sizer.Add(self._view_choice, 0, wx.EXPAND)
        self.SetSizer(main_sizer)

        self.Layout()

        self._bind_all()

        self._current_mode = "all"
        self._update_controls_state()

    def on_search(self, event):
        q = self._tree_search.GetValue()
        print(q)
        if len(q.strip()) == 0:
            if self.tree.is_in_find_mode():
                self.tree.end_find()
        else:
            self.tree.start_find(self._tree_search.GetValue(), self.mode)

    def _update_controls_state(self):
        _mode = self._current_mode
        _menu = self._tree_search.GetMenu()
        _menu.Enable(1, _mode == "all")
        _menu.Enable(2, _mode in ["all", "mine_objects"])
        _menu.Enable(3, _mode in ["all", "mine_objects"])
        _menu.Enable(4, _mode in ["all", "mine_objects"])
        _menu.Enable(5, _mode in ["all", "stations"])
        _menu.Enable(6, _mode in ["all", "bore_holes"])

    def _on_change_mode(self, event):
        if self._view_choice.GetSelection() == 0:
            _mode = "all"
            self.tree.change_mode("all")
        elif self._view_choice.GetSelection() == 1:
            _mode = "mine_objects"
        elif self._view_choice.GetSelection() == 2:
            _mode = "stations"
        elif self._view_choice.GetSelection() == 3:
            _mode = "bore_holes"
        else:
            return
        self.tree.change_mode(_mode)
        self._current_mode = _mode
        self._update_controls_state()

    def _bind_all(self):
        self.tree.Bind(EVT_WIDGET_TREE_SEL_CHANGED, self._on_sel_changed)
        self.tree.Bind(EVT_TREE_OPEN_SELF_EDITOR, self._on_open_self_editor)

    def _on_open_self_editor(self, event):
        if event.target is None:
            return
        focus = wx.GetApp().GetTopWindow().FindFocus()
        if focus is not None:
            window = focus.GetTopLevelParent()
        else:
            window = None
        if isinstance(event.target, MineObject):
            dlg = DialogCreateMineObject(window, event.target, _type="UPDATE")
        elif isinstance(event.target, Station):
            dlg = DialogCreateStation(window, event.target, _type="UPDATE")
        elif isinstance(event.target, BoreHole):
            dlg = DialogCreateBoreHole(window, event.target, _type="UPDATE")
        elif isinstance(event.target, OrigSampleSet):
            dlg = DialogCreateCore(window, event.target, _type="UPDATE")
        else:
            return
        if dlg.ShowModal() == wx.ID_OK:
            self.tree.reload_object(event.target)
            pubsub.pub.sendMessage("object.updated", o=event.target)

    def _on_sel_changed(self, event):
        if event.node is None:
            return
        _id = Identity(event.node.o, event.node.o)
        wx.PostEvent(self, ObjectSelectedEvent(target=self, identity=_id))

    def get_pane_info(self) -> str | None:
        return self._config_provider["aui_pane_info"]

    def save_pane_info(self, info: str):
        self._config_provider["aui_pane_info"] = info
        self._config_provider.flush()

    def _on_page_changed(self, event: wx.BookCtrlEvent):
        if self._notebook_configured:
            self._config_provider["notebook_page"] = self._notebook.GetSelection()
            self._config_provider.flush()

    def remove_selection(self, silence=False):
        self.tree._tree.UnselectAll()

    def select_by_identity(self, identity):
        if identity.rel_data_target is not None:
            return
        if (
            not isinstance(identity.rel_data_o, MineObject)
            and not isinstance(identity.rel_data_o, Station)
            and not isinstance(identity.rel_data_o, BoreHole)
            and not isinstance(identity.rel_data_o, OrigSampleSet)
        ):
            return
        self.tree.select_by_identity(identity)


class DatabaseWindow(wx.MiniFrame):
    def __init__(self, parent):
        super().__init__(
            parent,
            title="База данных разгрузки",
            size=wx.Size(800, 600),
            style=wx.DEFAULT_FRAME_STYLE | wx.RESIZE_BORDER,
        )
        self.menu = wx.MenuBar()
        m = wx.Menu()
        self.menu.Append(m, "Файл")
        m = wx.Menu()
        self.menu.Append(m, "Правка")
        m = wx.Menu()
        self.menu.Append(m, "Вид")
        self.statusbar = wx.StatusBar(self)
        self.toolbar = wx.ToolBar(self)
        self.SetMenuBar(self.menu)
        self.SetStatusBar(self.statusbar)
        self.SetToolBar(self.toolbar)
        self.SetIcon(wx.Icon(get_icon("database-settings")))
        sz = wx.BoxSizer(wx.VERTICAL)
        self.sw = wx.SplitterWindow(self, style=wx.SP_3DBORDER | wx.SP_LIVE_UPDATE)
        image_list = wx.ImageList(16, 16)
        self.list = wx.ListCtrl(self.sw, style=wx.LC_REPORT)
        self.list.AssignImageList(image_list, wx.IMAGE_LIST_SMALL)
        self.list.AppendColumn("Комментарий")
        self.list.AppendColumn("Дата")
        self.list.InsertItem(
            0, "[Выберите станцию]", image_list.Add(get_icon("error"))
        )
        sz.Add(self.sw, 1, wx.EXPAND)
        self.SetSizer(sz)
        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.Bind(wx.EVT_SHOW, self.on_show)

    def on_show(self, event):
        if not is_connected():
            dlg = StartDialog(self)
            if dlg.ShowModal() == wx.ID_OK:
                config.configure()
                _conf = config.get("database")
                init(_conf)
            self.tree = Objects(self.sw, self.menu, self.toolbar, self.statusbar)
            self.sw.SplitVertically(self.tree, self.list, 450)
            self.sw.SetSashGravity(0.5)
            self.Layout()
            self.Update()
        event.Skip()

    def on_close(self, event):
        self.Hide()
