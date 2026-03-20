import wx
from vtkmodules.wx.wxVTKRenderWindowInteractor import wxVTKRenderWindowInteractor
from vtkmodules.vtkInteractionWidgets import vtkOrientationMarkerWidget
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera

import vtkmodules.all as vtk


class ThreeDPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)

        # 1. Создание виджета VTK
        self.widget = wxVTKRenderWindowInteractor(self, -1)
        
        # после создания interactor
        style = vtkInteractorStyleTrackballCamera()
        self.widget.SetInteractorStyle(style)


        # 2. Настройка сцены VTK (рендерер, источники, актеры)
        self.ren = vtk.vtkRenderer()
        self.ren.SetBackground(1.0, 1.0, 1.0)
        self.widget.GetRenderWindow().AddRenderer(self.ren)

        camera = vtk.vtkCamera()
        camera.SetPosition(0.5, 0.5, 0.5)   # координаты камеры
        camera.SetFocalPoint(0, 0, 0)       # центр сцены
        camera.SetViewUp(0, 0, 1)           # ось «вверх» камеры
        self.ren.SetActiveCamera(camera)

        axes = vtk.vtkAxesActor()
        axes.SetTotalLength(5, 5, 5)       # длина осей
        axes.SetShaftTypeToCylinder()      # тип оси
        axes.SetCylinderRadius(0.02)       # толщина
        axes.GetXAxisCaptionActor2D().GetCaptionTextProperty().SetColor(1,0,0) # X красный
        axes.GetYAxisCaptionActor2D().GetCaptionTextProperty().SetColor(0,1,0) # Y зелёный
        axes.GetZAxisCaptionActor2D().GetCaptionTextProperty().SetColor(0,0,1) # Z синий

        # 1. Источник плоскости
        plane = vtk.vtkPlaneSource()
        plane.SetOrigin(-10, -10, 0)  # левый нижний угол
        plane.SetPoint1(10, -10, 0)   # x-направление
        plane.SetPoint2(-10, 10, 0)   # y-направление
        plane.SetResolution(20, 20)   # количество делений по x и y

        # 2. Mapper
        plane_mapper = vtk.vtkPolyDataMapper()
        plane_mapper.SetInputConnection(plane.GetOutputPort())

        # 3. Actor
        plane_actor = vtk.vtkActor()
        plane_actor.SetMapper(plane_mapper)
        plane_actor.GetProperty().SetRepresentationToWireframe()  # сетка
        plane_actor.GetProperty().SetColor(0.5, 0.5, 0.5)        # серый
        plane_actor.GetProperty().SetOpacity(0.3)                # полупрозрачность

        # 4. Добавляем в рендерер
        self.ren.AddActor(plane_actor)

        sz = wx.BoxSizer(wx.VERTICAL)
        sz.Add(self.widget, 1, wx.EXPAND)
        self.SetSizer(sz)

        wx.CallAfter(self.add_axes_widget)

    def add_axes_widget(self):
        axes = vtk.vtkAxesActor()
        axes.SetTotalLength(10,10,10)
        axes.SetShaftTypeToCylinder()
        axes.SetCylinderRadius(0.02)
        axes.GetXAxisCaptionActor2D().GetCaptionTextProperty().SetColor(1,0,0)
        axes.GetYAxisCaptionActor2D().GetCaptionTextProperty().SetColor(0,1,0)
        axes.GetZAxisCaptionActor2D().GetCaptionTextProperty().SetColor(0,0,1)

        self.axes_widget = vtkOrientationMarkerWidget()
        self.axes_widget.SetOrientationMarker(axes)
        self.axes_widget.SetInteractor(self.widget.GetRenderWindow().GetInteractor())
        self.axes_widget.SetViewport(0.0, 0.0, 0.2, 0.2)
        self.axes_widget.SetEnabled(1)
        self.axes_widget.InteractiveOff()

         # 4. Добавляем несколько цилиндров друг на друге
        heights = [1.0, 1.2, 1.8, 1.0]  # высоты цилиндров
        radius = 0.2
        z_offset = 2.0
        for h in heights:
            cyl = vtk.vtkCylinderSource()
            cyl.SetRadius(radius)
            cyl.SetHeight(h)
            cyl.SetResolution(24)
            transform = vtk.vtkTransform()
            transform.RotateX(90)  # Поворачиваем на 90° вокруг 
            transformFilter = vtk.vtkTransformPolyDataFilter()
            transformFilter.SetTransform(transform)
            transformFilter.SetInputConnection(cyl.GetOutputPort())
            transformFilter.Update()
            mapper = vtk.vtkPolyDataMapper()
            mapper.SetInputConnection(transformFilter.GetOutputPort())
            actor = vtk.vtkActor()
            actor.SetMapper(mapper)
            actor.GetProperty().SetColor(0.745, 0.706, 0.686)  # красный цвет
            # Позиция цилиндра: X=0, Y=0, Z = предыдущий Z + h/2
            actor.SetPosition(0, 0, z_offset + h/2)
            silhouette = vtk.vtkPolyDataSilhouette()
            silhouette.SetInputConnection(transformFilter.GetOutputPort())  # <-- объект
            silhouette.SetCamera(self.ren.GetActiveCamera())

            silhouetteMapper = vtk.vtkPolyDataMapper()
            silhouetteMapper.SetInputConnection(silhouette.GetOutputPort())

            silhouetteActor = vtk.vtkActor()
            silhouetteActor.SetMapper(silhouetteMapper)
            silhouetteActor.GetProperty().SetColor(0, 0, 0)  # цвет контура
            silhouetteActor.GetProperty().SetLineWidth(2)
            silhouetteActor.SetPosition(0, 0, z_offset + h/2)

            self.ren.AddActor(silhouetteActor)
            z_offset += h + 0.1  # сдвигаем для следующего цилиндра
            self.ren.AddActor(actor)
        self.ren.ResetCamera()
        self.ren.ResetCameraClippingRange()
